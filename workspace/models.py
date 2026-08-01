from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from uuid6 import uuid7


class Workspace(BaseModel):
    """
    Represents a workspace known to DOOM.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        arbitrary_types_allowed=True,
    )

    id: str = Field(default_factory=lambda: str(uuid7()))

    name: str

    root_path: Path

    doom_path: Path

    created_at: datetime = Field(default_factory=datetime.utcnow)

    last_opened: datetime = Field(default_factory=datetime.utcnow)

    is_active: bool = False


class ProjectConfig(BaseModel):
    """
    Configuration stored inside .doom/config.json
    """

    model_config = ConfigDict(validate_assignment=True)

    project_name: str

    project_version: str = "1.0.0"

    model_provider: str = "ollama"

    default_model: str = "qwen3"

    # Context assembled per request. The effective ceiling is
    # the selected model's own context length, so the UI clamps
    # this against the live value rather than trusting it alone.
    context_tokens: int = Field(
        default=12_000,
        ge=1_000,
        le=1_000_000,
    )

    indexed: bool = False

    last_scan: datetime | None = None


class ProjectDNA(BaseModel):
    """
    Living knowledge of the project.
    """

    model_config = ConfigDict(validate_assignment=True)

    purpose: str = ""

    description: str = ""

    languages: list[str] = Field(default_factory=list)

    frameworks: list[str] = Field(default_factory=list)

    databases: list[str] = Field(default_factory=list)

    architecture: str = ""

    coding_style: str = ""

    testing_strategy: str = ""

    current_goal: str = ""

    active_features: list[str] = Field(default_factory=list)

    recent_decisions: list[str] = Field(default_factory=list)

    known_issues: list[str] = Field(default_factory=list)

    technical_debt: list[str] = Field(default_factory=list)

    roadmap: list[str] = Field(default_factory=list)

    ai_summary: str = ""

    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
    )

    last_updated: datetime = Field(default_factory=datetime.utcnow)

    metadata: dict[str, Any] = Field(default_factory=dict)