from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from planner.llm import LLMClient

from tools.models import ToolStatus
from tools.registry import ToolRegistry

from validator.diagnosis import (
    FailureDiagnoser,
)
from validator.models import (
    Diagnosis,
    FailureKind,
    RecoveryReport,
    RepairAction,
    RepairAttempt,
    ValidationResult,
)
from validator.snapshot import (
    WorkspaceSnapshot,
)
from validator.validator import (
    ValidationEngine,
)


REPAIR_SYSTEM_PROMPT = """
You are the controlled repair component inside DOOM.

A previous code change failed deterministic validation.

Your job is to propose ONE minimal exact-text repair.

Rules:

1. Return JSON only.
2. Do not use Markdown fences.
3. You may modify only the supplied target.
4. old must be copied exactly from CURRENT FILE STATE.
5. Prefer the smallest possible change.
6. Do not rewrite the entire file unless absolutely necessary.
7. Do not use shell commands.
8. Do not change tests merely to make broken code pass.
9. Preserve the original task intent.
10. If the evidence does not support a safe repair, do not invent one.

Required JSON:

{
  "target": "path",
  "old": "exact existing text",
  "new": "replacement text",
  "expected_occurrences": 1,
  "explanation": "string"
}
""".strip()


class RepairError(RuntimeError):
    """Repair generation failed."""


class RecoveryEngine:
    """Bounded repair, re-validation and deterministic rollback."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        llm: LLMClient,
        max_repair_attempts: int = 3,
        command_timeout: int = 120,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        if max_repair_attempts < 0:
            raise ValueError(
                "max_repair_attempts cannot be negative."
            )

        self.llm = llm

        self.max_repair_attempts = (
            max_repair_attempts
        )

        self.tools = ToolRegistry(
            self.root
        )

        self.validator = ValidationEngine(
            self.root,
            command_timeout=command_timeout,
        )

        self.diagnoser = FailureDiagnoser(
            llm
        )

    def recover(
        self,
        *,
        snapshot: WorkspaceSnapshot,
        targets: list[str],
        commands: list[list[str]] | None = None,
    ) -> RecoveryReport:

        initial = self.validator.validate(
            targets=targets,
            commands=commands,
        )

        if initial.passed:
            return RecoveryReport(
                success=True,
                rolled_back=False,
                initial_validation=initial,
                final_validation=initial,
                attempts=[],
                failure_kind=None,
                message=(
                    "Validation passed; recovery was "
                    "not required."
                ),
            )

        try:
            diagnosis = self.diagnoser.diagnose(
                initial
            )

        except Exception as exc:
            snapshot.restore()

            final = self.validator.validate(
                targets=targets,
                commands=commands,
            )

            return RecoveryReport(
                success=False,
                rolled_back=True,
                initial_validation=initial,
                final_validation=final,
                attempts=[],
                failure_kind=FailureKind.MODEL_FAILURE,
                message=(
                    "Diagnosis failed; snapshot restored. "
                    f"{exc}"
                ),
            )

        # Infrastructure/policy problems should not trigger
        # source-code mutation attempts.
        if diagnosis.failure_kind in {
            FailureKind.POLICY_DENIAL,
            FailureKind.COMMAND_FAILURE,
            FailureKind.MODEL_FAILURE,
            FailureKind.TOOL_FAILURE,
        }:
            snapshot.restore()

            final = self.validator.validate(
                targets=targets,
                commands=commands,
            )

            return RecoveryReport(
                success=False,
                rolled_back=True,
                initial_validation=initial,
                final_validation=final,
                attempts=[],
                failure_kind=diagnosis.failure_kind,
                message=(
                    "Failure is not eligible for autonomous "
                    "source repair; snapshot restored."
                ),
            )

        attempts: list[
            RepairAttempt
        ] = []

        current_validation = initial

        for attempt_number in range(
            1,
            self.max_repair_attempts + 1,
        ):

            target = self._select_target(
                targets
            )

            if target is None:
                break

            try:
                action = self._generate_repair(
                    target=target,
                    diagnosis=diagnosis,
                    validation=current_validation,
                )

            except Exception as exc:

                attempts.append(
                    RepairAttempt(
                        attempt=attempt_number,
                        diagnosis=diagnosis,
                        applied=False,
                        message=(
                            f"Repair generation failed: {exc}"
                        ),
                    )
                )

                break

            if action.target != target:

                attempts.append(
                    RepairAttempt(
                        attempt=attempt_number,
                        diagnosis=diagnosis,
                        applied=False,
                        message=(
                            "Repair model targeted an "
                            "unapproved file."
                        ),
                    )
                )

                break

            result = self.tools.patch.replace(
                action.target,
                old=action.old,
                new=action.new,
                expected_occurrences=(
                    action.expected_occurrences
                ),
            )

            if result.status not in {
                ToolStatus.SUCCESS,
                ToolStatus.NO_CHANGE,
            }:

                attempts.append(
                    RepairAttempt(
                        attempt=attempt_number,
                        diagnosis=diagnosis,
                        applied=False,
                        message=result.message,
                        diff=result.diff,
                    )
                )

                # Stale repair: gather fresh evidence on
                # the next loop instead of forcing it.
                current_validation = (
                    self.validator.validate(
                        targets=targets,
                        commands=commands,
                    )
                )

                continue

            current_validation = (
                self.validator.validate(
                    targets=targets,
                    commands=commands,
                )
            )

            attempts.append(
                RepairAttempt(
                    attempt=attempt_number,
                    diagnosis=diagnosis,
                    applied=True,
                    message=action.explanation,
                    diff=result.diff,
                    validation=current_validation,
                )
            )

            if current_validation.passed:

                return RecoveryReport(
                    success=True,
                    rolled_back=False,
                    initial_validation=initial,
                    final_validation=current_validation,
                    attempts=attempts,
                    failure_kind=None,
                    message=(
                        "Repair succeeded and validation passed."
                    ),
                )

            try:
                diagnosis = (
                    self.diagnoser.diagnose(
                        current_validation
                    )
                )

            except Exception:
                break

            if diagnosis.failure_kind in {
                FailureKind.POLICY_DENIAL,
                FailureKind.COMMAND_FAILURE,
                FailureKind.MODEL_FAILURE,
                FailureKind.TOOL_FAILURE,
            }:
                break

        snapshot.restore()

        final = self.validator.validate(
            targets=targets,
            commands=commands,
        )

        return RecoveryReport(
            success=False,
            rolled_back=True,
            initial_validation=initial,
            final_validation=final,
            attempts=attempts,
            failure_kind=FailureKind.REPAIR_EXHAUSTED,
            message=(
                "Repair budget exhausted or repair became "
                "unsafe; snapshot restored."
            ),
        )

    def _select_target(
        self,
        targets: list[str],
    ) -> str | None:

        for target in targets:

            path = (
                self.root
                / target
            ).resolve()

            try:
                path.relative_to(
                    self.root
                )
            except ValueError:
                continue

            if (
                path.exists()
                and path.is_file()
                and path.suffix == ".py"
            ):
                return target

        return None

    def _generate_repair(
        self,
        *,
        target: str,
        diagnosis: Diagnosis,
        validation: ValidationResult,
    ) -> RepairAction:

        read_result = (
            self.tools.filesystem.read(
                target
            )
        )

        if (
            read_result.status
            != ToolStatus.SUCCESS
        ):
            raise RepairError(
                f"Could not read repair target: "
                f"{read_result.message}"
            )

        evidence = "\n\n".join(
            (
                f"{check.name}\n"
                f"{check.message}\n"
                f"{check.output or ''}"
            )
            for check
            in validation.checks
            if not check.passed
        )

        prompt = f"""
APPROVED REPAIR TARGET:

{target}

DIAGNOSIS:

{diagnosis.model_dump_json(indent=2)}

VALIDATION EVIDENCE:

{evidence}

CURRENT FILE STATE:

{read_result.content or ""}

Generate one exact repair patch.

Return JSON only.
""".strip()

        try:
            response = self.llm.generate(
                system=REPAIR_SYSTEM_PROMPT,
                prompt=prompt,
            )

            data = json.loads(
                response.content
            )

            return RepairAction.model_validate(
                data
            )

        except (
            json.JSONDecodeError,
            ValidationError,
        ) as exc:
            raise RepairError(
                f"Invalid repair response: {exc}"
            ) from exc