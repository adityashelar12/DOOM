from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ContextItemType(str, Enum):
    PROJECT_DNA = "project_dna"
    MEMORY = "memory"
    SOURCE = "source"
    SYMBOL = "symbol"


class ContextItem(BaseModel):
    """One candidate piece of information for the LLM context."""

    type: ContextItemType
    content: str

    source: str | None = None
    relevance: float = Field(default=0.0, ge=0.0)
    priority: int = Field(default=5, ge=1, le=10)

    estimated_tokens: int = Field(default=0, ge=0)


class ContextPackage(BaseModel):
    """Final bounded context prepared for an LLM request."""

    task: str

    items: list[ContextItem] = Field(
        default_factory=list
    )

    estimated_tokens: int = Field(
        default=0,
        ge=0,
    )

    budget_tokens: int = Field(
        ge=1,
    )

    truncated: bool = False