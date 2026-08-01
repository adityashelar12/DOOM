from __future__ import annotations

from pathlib import Path

from planner.models import (
    ExecutionPlan,
    PlanAction,
    PlanRisk,
)


class PlanValidationError(ValueError):
    """Raised when a structurally valid plan is unsafe or inconsistent."""


class PlanValidator:
    """Deterministically validates execution plans."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

    def validate(
        self,
        plan: ExecutionPlan,
    ) -> ExecutionPlan:

        self._validate_ids(plan)
        self._validate_dependencies(plan)
        self._validate_targets(plan)
        self._validate_risk(plan)
        self._validate_code_change_validation(plan)

        return plan

    @staticmethod
    def _validate_ids(
        plan: ExecutionPlan,
    ) -> None:

        ids = [
            step.id
            for step in plan.steps
        ]

        if len(ids) != len(set(ids)):
            raise PlanValidationError(
                "Plan contains duplicate step IDs."
            )

        expected = list(
            range(1, len(ids) + 1)
        )

        if sorted(ids) != expected:
            raise PlanValidationError(
                "Plan step IDs must be contiguous starting at 1."
            )

    @staticmethod
    def _validate_dependencies(
        plan: ExecutionPlan,
    ) -> None:

        known_ids = {
            step.id
            for step in plan.steps
        }

        for step in plan.steps:
            for dependency in step.depends_on:

                if dependency not in known_ids:
                    raise PlanValidationError(
                        f"Step {step.id} depends on "
                        f"unknown step {dependency}."
                    )

                if dependency >= step.id:
                    raise PlanValidationError(
                        f"Step {step.id} depends on "
                        f"non-prior step {dependency}."
                    )

    def _validate_targets(
        self,
        plan: ExecutionPlan,
    ) -> None:

        for step in plan.steps:
            for target in step.targets:
                self._validate_target(
                    step.action,
                    target,
                )

    def _validate_target(
        self,
        action: PlanAction,
        target: str,
    ) -> None:

        target = target.strip()

        if not target:
            raise PlanValidationError(
                "Plan contains an empty target."
            )

        candidate = Path(target)

        if candidate.is_absolute():
            raise PlanValidationError(
                f"Absolute target paths are forbidden: {target}"
            )

        resolved = (
            self.root
            / candidate
        ).resolve()

        try:
            resolved.relative_to(self.root)

        except ValueError as exc:
            raise PlanValidationError(
                f"Target escapes workspace: {target}"
            ) from exc

        protected = {
            ".git",
            ".venv",
            ".doom",
        }

        parts = candidate.parts

        if any(
            part in protected
            for part in parts
        ):
            raise PlanValidationError(
                f"Protected path targeted: {target}"
            )

        if action in {
            PlanAction.INSPECT,
            PlanAction.MODIFY,
            PlanAction.DELETE,
        }:
            if not resolved.exists():
                raise PlanValidationError(
                    f"Target does not exist: {target}"
                )

    @staticmethod
    def _validate_risk(
        plan: ExecutionPlan,
    ) -> None:

        for step in plan.steps:

            if step.action == PlanAction.DELETE:
                if step.risk != PlanRisk.HIGH:
                    raise PlanValidationError(
                        f"DELETE step {step.id} "
                        "must be high risk."
                    )

                if not step.requires_confirmation:
                    raise PlanValidationError(
                        f"DELETE step {step.id} "
                        "must require confirmation."
                    )

            if (
                step.risk == PlanRisk.HIGH
                and not step.requires_confirmation
            ):
                raise PlanValidationError(
                    f"High-risk step {step.id} "
                    "must require confirmation."
                )

    @staticmethod
    def _validate_code_change_validation(
        plan: ExecutionPlan,
    ) -> None:

        change_steps = [
            step
            for step in plan.steps
            if step.action in {
                PlanAction.CREATE,
                PlanAction.MODIFY,
                PlanAction.DELETE,
            }
        ]

        if not change_steps:
            return

        verification_steps = [
            step
            for step in plan.steps
            if step.action in {
                PlanAction.TEST,
                PlanAction.VALIDATE,
            }
        ]

        if not verification_steps:
            raise PlanValidationError(
                "Plans that change code must include "
                "a test or validation step."
            )

        last_change = max(
            step.id
            for step in change_steps
        )

        if not any(
            step.id > last_change
            for step in verification_steps
        ):
            raise PlanValidationError(
                "At least one verification step must "
                "occur after the final code change."
            )