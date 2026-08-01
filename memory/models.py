from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class MemoryType(str, Enum):
    GOAL = "goal"
    ARCHITECTURE = "architecture"
    DECISION = "decision"
    FAILURE = "failure"
    LESSON = "lesson"
    TASK = "task"
    USER_INSTRUCTION = "user_instruction"
    NOTE = "note"


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class ProjectMemory(BaseModel):
    """One durable unit of project memory."""

    model_config = ConfigDict(frozen=True)

    id: str
    type: MemoryType
    content: str

    status: MemoryStatus = MemoryStatus.ACTIVE

    importance: int = Field(
        default=5,
        ge=1,
        le=10,
    )

    tags: tuple[str, ...] = ()
    source: str | None = None

    created_at: datetime
    updated_at: datetime


class MemorySearchResult(BaseModel):
    """Memory returned by the retrieval engine."""

    memory: ProjectMemory
    score: float = Field(ge=0.0)


class ProjectDNA(BaseModel):
    """Stable high-level identity of a DOOM project."""

    name: str
    description: str | None = None

    goals: list[str] = Field(default_factory=list)
    architecture: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)
    lessons: list[str] = Field(default_factory=list)