from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ExecutionStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    DENIED = "denied"
    SKIPPED = "skipped"


class ActionType(str, Enum):
    READ = "read"
    CREATE = "create"
    PATCH = "patch"
    DELETE = "delete"
    COMMAND = "command"
    NONE = "none"


class ExecutionAction(BaseModel):
    """Exact action proposed for one approved plan step."""

    model_config = ConfigDict(extra="forbid")

    action: ActionType

    target: str | None = None

    content: str | None = None
    old: str | None = None
    new: str | None = None

    expected_occurrences: int = Field(
        default=1,
        ge=1,
    )

    command: list[str] | None = None

    explanation: str = Field(
        min_length=1,
        max_length=2000,
    )


class StepExecutionResult(BaseModel):
    """Result of executing one plan step."""

    step_id: int = Field(ge=1)
    status: ExecutionStatus

    action: ActionType

    message: str

    target: str | None = None
    diff: str | None = None
    output: str | None = None


class ExecutionReport(BaseModel):
    """Complete execution record for one plan."""

    objective: str

    results: list[StepExecutionResult] = Field(
        default_factory=list
    )

    success: bool = False