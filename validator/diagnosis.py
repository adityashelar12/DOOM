from __future__ import annotations

import json

from pydantic import ValidationError

from planner.llm import LLMClient

from validator.models import (
    Diagnosis,
    FailureKind,
    ValidationResult,
)


DIAGNOSIS_SYSTEM_PROMPT = """
You are the failure diagnosis component inside DOOM.

You receive deterministic validation evidence.

Your job is to identify the most likely software failure.

Do not propose shell commands.
Do not claim a repair has been performed.
Do not invent files or errors that are absent from the evidence.

Return JSON only.

Required shape:

{
  "failure_kind": "validation_failure",
  "summary": "string",
  "evidence": "string"
}

Allowed failure_kind values:

model_failure
tool_failure
command_failure
validation_failure
policy_denial
repair_exhausted
unknown
""".strip()


class DiagnosisError(RuntimeError):
    """Failure evidence could not be diagnosed safely."""


class FailureDiagnoser:

    def __init__(
        self,
        llm: LLMClient | None = None,
    ) -> None:

        self.llm = llm

    def diagnose(
        self,
        validation: ValidationResult,
    ) -> Diagnosis:

        combined = "\n\n".join(
            filter(
                None,
                (
                    (
                        f"{check.name}\n"
                        f"{check.message}\n"
                        f"{check.output or ''}"
                    )
                    for check
                    in validation.checks
                    if not check.status.value
                    == "passed"
                ),
            )
        )

        lower = combined.lower()

        if (
            "denied" in lower
            or "not allowed" in lower
        ):
            return Diagnosis(
                failure_kind=FailureKind.POLICY_DENIAL,
                summary=(
                    "Validation was blocked by execution policy."
                ),
                evidence=combined,
            )

        if (
            "timed out" in lower
            or "failed to run" in lower
        ):
            return Diagnosis(
                failure_kind=FailureKind.COMMAND_FAILURE,
                summary=(
                    "Validation infrastructure could not "
                    "successfully execute a command."
                ),
                evidence=combined,
            )

        if self.llm is None:
            return Diagnosis(
                failure_kind=FailureKind.VALIDATION_FAILURE,
                summary=(
                    "Deterministic validation detected "
                    "a software failure."
                ),
                evidence=combined,
            )

        prompt = f"""
VALIDATION EVIDENCE:

{combined}

Diagnose the failure.

Return JSON only.
""".strip()

        try:
            response = self.llm.generate(
                system=DIAGNOSIS_SYSTEM_PROMPT,
                prompt=prompt,
            )

            data = json.loads(
                response.content
            )

            return Diagnosis.model_validate(
                data
            )

        except (
            json.JSONDecodeError,
            ValidationError,
            Exception,
        ) as exc:
            raise DiagnosisError(
                f"Diagnosis failed: {exc}"
            ) from exc