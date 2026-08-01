from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from executor.models import ExecutionReport
from planner.models import ExecutionPlan
from validator.models import (
    RecoveryReport,
    ValidationResult,
)


class RunStatus(str, Enum):
    CREATED = "created"
    PLANNING = "planning"
    PLANNED = "planned"
    SNAPSHOTTED = "snapshotted"
    EXECUTING = "executing"
    VALIDATING = "validating"
    RECOVERING = "recovering"
    COMPLETED = "completed"
    FAILED = "failed"


class RunFailureKind(str, Enum):
    PLANNING = "planning"
    SNAPSHOT = "snapshot"
    EXECUTION = "execution"
    VALIDATION = "validation"
    RECOVERY = "recovery"
    INFRASTRUCTURE = "infrastructure"
    UNKNOWN = "unknown"


class RunFailure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RunFailureKind
    message: str


class RunResult(BaseModel):
    """
    Complete auditable result of one orchestrated DOOM run.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: str
    objective: str

    status: RunStatus
    success: bool = False

   
    plan: ExecutionPlan | None = None
    execution: ExecutionReport | None = None
    validation: ValidationResult | None = None
    recovery: RecoveryReport | None = None

    mutation_targets: list[str] = Field(
        default_factory=list
    )

    validation_commands: list[list[str]] = Field(
        default_factory=list
    )

    failure: RunFailure | None = None