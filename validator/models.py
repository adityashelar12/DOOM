from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ValidationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"


class FailureKind(str, Enum):
    MODEL_FAILURE = "model_failure"
    TOOL_FAILURE = "tool_failure"
    COMMAND_FAILURE = "command_failure"
    VALIDATION_FAILURE = "validation_failure"
    POLICY_DENIAL = "policy_denial"
    REPAIR_EXHAUSTED = "repair_exhausted"
    UNKNOWN = "unknown"


class ValidationCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: ValidationStatus
    message: str
    output: str | None = None

    @property
    def passed(self) -> bool:
        return self.status == ValidationStatus.PASSED

class ValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ValidationStatus
    checks: list[ValidationCheck] = Field(
        default_factory=list
    )

    @property
    def passed(self) -> bool:
        return self.status == ValidationStatus.PASSED


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    failure_kind: FailureKind
    summary: str
    evidence: str = ""


class RepairAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str
    old: str
    new: str

    expected_occurrences: int = Field(
        default=1,
        ge=1,
    )

    explanation: str = Field(
        min_length=1,
        max_length=2000,
    )


class RepairAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempt: int = Field(ge=1)
    diagnosis: Diagnosis

    applied: bool
    message: str

    diff: str | None = None
    validation: ValidationResult | None = None


class RecoveryReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool
    rolled_back: bool

    initial_validation: ValidationResult
    final_validation: ValidationResult

    attempts: list[RepairAttempt] = Field(
        default_factory=list
    )

    failure_kind: FailureKind | None = None
    message: str