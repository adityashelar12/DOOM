from __future__ import annotations

from pathlib import Path

from memory.database import MemoryDatabase
from memory.models import (
    MemoryStatus,
    MemoryType,
    ProjectDNA,
)


class ProjectDNABuilder:
    """Builds compact project identity from durable memory."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:
        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.database = MemoryDatabase(
            self.root
        )

    def build(
        self,
        *,
        project_name: str | None = None,
        description: str | None = None,
    ) -> ProjectDNA:

        memories = self.database.list_memories(
            status=MemoryStatus.ACTIVE
        )

        grouped: dict[
            MemoryType,
            list[str],
        ] = {
            memory_type: []
            for memory_type in MemoryType
        }

        for memory in memories:
            grouped[memory.type].append(
                memory.content
            )

        return ProjectDNA(
            name=project_name or self.root.name,
            description=description,
            goals=grouped[MemoryType.GOAL],
            architecture=grouped[
                MemoryType.ARCHITECTURE
            ],
            decisions=grouped[
                MemoryType.DECISION
            ],
            instructions=grouped[
                MemoryType.USER_INSTRUCTION
            ],
            lessons=grouped[
                MemoryType.LESSON
            ],
        )