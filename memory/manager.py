from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from uuid6 import uuid7

from memory.database import MemoryDatabase
from memory.models import (
    MemoryStatus,
    MemoryType,
    ProjectMemory,
)


class MemoryManager:
    """Creates and manages durable project memories."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:
        self.database = MemoryDatabase(
            workspace_root
        )

    def remember(
        self,
        content: str,
        *,
        memory_type: MemoryType,
        importance: int = 5,
        tags: tuple[str, ...] = (),
        source: str | None = None,
    ) -> ProjectMemory:

        content = content.strip()

        if not content:
            raise ValueError(
                "Memory content cannot be empty."
            )

        now = datetime.now(timezone.utc)

        memory = ProjectMemory(
            id=str(uuid7()),
            type=memory_type,
            content=content,
            status=MemoryStatus.ACTIVE,
            importance=importance,
            tags=tags,
            source=source,
            created_at=now,
            updated_at=now,
        )

        self.database.upsert(memory)

        return memory

    def set_status(
        self,
        memory_id: str,
        status: MemoryStatus,
    ) -> ProjectMemory:

        existing = self.database.get(
            memory_id
        )

        if existing is None:
            raise KeyError(
                f"Memory not found: {memory_id}"
            )

        updated = existing.model_copy(
            update={
                "status": status,
                "updated_at": datetime.now(
                    timezone.utc
                ),
            }
        )

        self.database.upsert(updated)

        return updated

    def forget(
        self,
        memory_id: str,
    ) -> None:
        self.database.delete(memory_id)

    def get(
        self,
        memory_id: str,
    ) -> ProjectMemory | None:
        return self.database.get(memory_id)