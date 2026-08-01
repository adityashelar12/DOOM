from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class NodeType(str, Enum):
    """Types of entities represented in the knowledge graph."""

    FILE = "file"
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    MODULE = "module"


class EdgeType(str, Enum):
    """Relationships between knowledge graph nodes."""

    CONTAINS = "contains"
    IMPORTS = "imports"
    CALLS = "calls"
    DEFINES = "defines"
    DEPENDS_ON = "depends_on"


class KnowledgeNode(BaseModel):
    """A single entity in the repository knowledge graph."""

    model_config = ConfigDict(frozen=True)

    id: str
    type: NodeType
    name: str

    file_path: str | None = None
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)

    metadata: dict[str, str] = Field(
        default_factory=dict
    )


class KnowledgeEdge(BaseModel):
    """A directed relationship between two graph nodes."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    target_id: str
    type: EdgeType

    metadata: dict[str, str] = Field(
        default_factory=dict
    )


class KnowledgeGraphSnapshot(BaseModel):
    """Complete deterministic representation of a graph build."""

    nodes: list[KnowledgeNode] = Field(
        default_factory=list
    )

    edges: list[KnowledgeEdge] = Field(
        default_factory=list
    )