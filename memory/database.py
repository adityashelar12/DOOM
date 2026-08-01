from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from memory.models import (
    MemoryStatus,
    MemoryType,
    ProjectMemory,
)


class MemoryDatabase:
    """Persistent SQLite storage for project memory."""

    DATABASE_NAME = "memory.db"

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:
        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.database_path = (
            self.root
            / ".doom"
            / self.DATABASE_NAME
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA journal_mode=WAL;"
        )

        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    status TEXT NOT NULL,
                    importance INTEGER NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    source TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_memory_type
                ON memories(type);

                CREATE INDEX IF NOT EXISTS idx_memory_status
                ON memories(status);

                CREATE INDEX IF NOT EXISTS idx_memory_importance
                ON memories(importance);
                """
            )

    def upsert(
        self,
        memory: ProjectMemory,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO memories (
                    id,
                    type,
                    content,
                    status,
                    importance,
                    tags_json,
                    source,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(id)
                DO UPDATE SET
                    type = excluded.type,
                    content = excluded.content,
                    status = excluded.status,
                    importance = excluded.importance,
                    tags_json = excluded.tags_json,
                    source = excluded.source,
                    updated_at = excluded.updated_at
                """,
                (
                    memory.id,
                    memory.type.value,
                    memory.content,
                    memory.status.value,
                    memory.importance,
                    json.dumps(memory.tags),
                    memory.source,
                    memory.created_at.isoformat(),
                    memory.updated_at.isoformat(),
                ),
            )

    def get(
        self,
        memory_id: str,
    ) -> ProjectMemory | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM memories
                WHERE id = ?
                """,
                (memory_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_memory(row)

    def list_memories(
        self,
        *,
        status: MemoryStatus | None = None,
        memory_type: MemoryType | None = None,
    ) -> list[ProjectMemory]:

        query = "SELECT * FROM memories WHERE 1=1"
        parameters: list[str] = []

        if status is not None:
            query += " AND status = ?"
            parameters.append(status.value)

        if memory_type is not None:
            query += " AND type = ?"
            parameters.append(memory_type.value)

        query += """
            ORDER BY
                importance DESC,
                updated_at DESC
        """

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [
            self._row_to_memory(row)
            for row in rows
        ]

    def delete(
        self,
        memory_id: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM memories
                WHERE id = ?
                """,
                (memory_id,),
            )

    @staticmethod
    def _row_to_memory(
        row: sqlite3.Row,
    ) -> ProjectMemory:

        return ProjectMemory(
            id=row["id"],
            type=MemoryType(row["type"]),
            content=row["content"],
            status=MemoryStatus(row["status"]),
            importance=row["importance"],
            tags=tuple(
                json.loads(row["tags_json"])
            ),
            source=row["source"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )