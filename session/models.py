from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class SessionStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"


class FileOperation(str, Enum):
    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"


class ModifiedFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str

    operation: FileOperation

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )


class TodoItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    description: str

    completed: bool = False

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    title: str

    description: str

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )


class SessionRun(BaseModel):
    """
    Lightweight representation of one completed
    orchestrator run.

    The orchestrator owns the detailed RunResult.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: str

    objective: str

    success: bool

    modified_files: list[str] = Field(
        default_factory=list
    )

    started_at: datetime

    completed_at: datetime


class SessionMemory(BaseModel):
    """
    Engineering memory only.

    Never stores prompts, conversations,
    or model reasoning.
    """

    model_config = ConfigDict(extra="forbid")

    current_objective: str | None = None

    completed_objectives: list[str] = Field(
        default_factory=list
    )

    modified_files: list[ModifiedFile] = Field(
        default_factory=list
    )

    created_files: list[str] = Field(
        default_factory=list
    )

    deleted_files: list[str] = Field(
        default_factory=list
    )

    decisions: list[Decision] = Field(
        default_factory=list
    )

    todos: list[TodoItem] = Field(
        default_factory=list
    )

    successful_runs: int = 0

    failed_runs: int = 0

    successful_repairs: int = 0

    failed_repairs: int = 0


class SessionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str

    status: SessionStatus

    started_at: datetime

    updated_at: datetime

    total_runs: int

    successful_runs: int

    failed_runs: int


class SessionResult(BaseModel):
    """
    Complete persisted session.
    """

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    status: SessionStatus = SessionStatus.ACTIVE

    started_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    version: int = 1

    memory: SessionMemory = Field(
        default_factory=SessionMemory
    )

    runs: list[SessionRun] = Field(
        default_factory=list
    )

    @property
    def total_runs(self) -> int:
        return len(self.runs)