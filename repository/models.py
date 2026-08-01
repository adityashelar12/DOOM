from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class FileKind(str, Enum):
    """High-level classification of a repository file."""

    SOURCE = "source"
    TEST = "test"
    CONFIG = "config"
    DOCUMENTATION = "documentation"
    DATA = "data"
    OTHER = "other"


class RepositoryFile(BaseModel):
    """Metadata describing one file discovered in a repository."""

    model_config = ConfigDict(frozen=True)

    path: Path
    relative_path: Path
    extension: str
    size_bytes: int = Field(ge=0)

    language: str | None = None
    kind: FileKind = FileKind.OTHER

    is_entry_point: bool = False


class RepositoryStats(BaseModel):
    """Aggregate statistics produced by a repository scan."""

    total_files: int = Field(default=0, ge=0)
    total_size_bytes: int = Field(default=0, ge=0)

    languages: dict[str, int] = Field(default_factory=dict)
    file_kinds: dict[str, int] = Field(default_factory=dict)


class RepositorySnapshot(BaseModel):
    """
    Complete deterministic result of a repository scan.

    This model contains metadata only. File contents are intentionally
    excluded and will be retrieved selectively by later subsystems.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    root: Path

    files: list[RepositoryFile] = Field(default_factory=list)
    directories: list[Path] = Field(default_factory=list)

    entry_points: list[Path] = Field(default_factory=list)
    dependency_files: list[Path] = Field(default_factory=list)
    config_files: list[Path] = Field(default_factory=list)
    test_files: list[Path] = Field(default_factory=list)

    stats: RepositoryStats = Field(default_factory=RepositoryStats)