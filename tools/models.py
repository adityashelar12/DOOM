from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ToolOperation(str, Enum):
    READ = "read"
    CREATE = "create"
    WRITE = "write"
    DELETE = "delete"
    SEARCH = "search"
    PATCH = "patch"


class ToolStatus(str, Enum):
    SUCCESS = "success"
    DENIED = "denied"
    FAILED = "failed"
    NO_CHANGE = "no_change"


class ToolResult(BaseModel):
    """Standard result returned by every DOOM tool."""

    model_config = ConfigDict(extra="forbid")

    operation: ToolOperation
    status: ToolStatus

    target: str | None = None
    message: str

    content: str | None = None
    diff: str | None = None

    metadata: dict[str, str | int | bool] = Field(
        default_factory=dict
    )


class SearchMatch(BaseModel):
    """One deterministic repository search match."""

    path: str
    line: int = Field(ge=1)
    column: int = Field(ge=1)
    text: str