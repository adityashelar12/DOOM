from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from knowledge.models import (
    EdgeType,
    KnowledgeEdge,
    KnowledgeNode,
    NodeType,
)


class KnowledgeDatabase:
    """Persistent SQLite storage for the DOOM knowledge graph."""

    DATABASE_NAME = "knowledge.db"

    def __init__(self, workspace_root: Path | str) -> None:
        self.workspace_root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.database_path = (
            self.workspace_root
            / ".doom"
            / self.DATABASE_NAME
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        """Create a configured SQLite connection."""

        connection = sqlite3.connect(self.database_path)

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA journal_mode=WAL;"
        )

        connection.execute(
            "PRAGMA foreign_keys=ON;"
        )

        return connection

    def _initialize(self) -> None:
        """Create the graph schema."""

        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    file_path TEXT,
                    line_start INTEGER,
                    line_end INTEGER,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS edges (
                    source_id TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',

                    PRIMARY KEY (
                        source_id,
                        target_id,
                        type
                    ),

                    FOREIGN KEY (source_id)
                        REFERENCES nodes(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY (target_id)
                        REFERENCES nodes(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_nodes_name
                ON nodes(name);

                CREATE INDEX IF NOT EXISTS idx_nodes_file
                ON nodes(file_path);

                CREATE INDEX IF NOT EXISTS idx_edges_source
                ON edges(source_id);

                CREATE INDEX IF NOT EXISTS idx_edges_target
                ON edges(target_id);
                """
            )

    def upsert_node(
        self,
        node: KnowledgeNode,
    ) -> None:
        """Insert or update a graph node."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO nodes (
                    id,
                    type,
                    name,
                    file_path,
                    line_start,
                    line_end,
                    metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(id)
                DO UPDATE SET
                    type = excluded.type,
                    name = excluded.name,
                    file_path = excluded.file_path,
                    line_start = excluded.line_start,
                    line_end = excluded.line_end,
                    metadata_json = excluded.metadata_json
                """,
                (
                    node.id,
                    node.type.value,
                    node.name,
                    node.file_path,
                    node.line_start,
                    node.line_end,
                    json.dumps(node.metadata),
                ),
            )

    def upsert_edge(
        self,
        edge: KnowledgeEdge,
    ) -> None:
        """Insert or update a graph relationship."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO edges (
                    source_id,
                    target_id,
                    type,
                    metadata_json
                )
                VALUES (?, ?, ?, ?)

                ON CONFLICT (
                    source_id,
                    target_id,
                    type
                )
                DO UPDATE SET
                    metadata_json = excluded.metadata_json
                """,
                (
                    edge.source_id,
                    edge.target_id,
                    edge.type.value,
                    json.dumps(edge.metadata),
                ),
            )

    def get_node(
        self,
        node_id: str,
    ) -> KnowledgeNode | None:
        """Retrieve a graph node by deterministic ID."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM nodes
                WHERE id = ?
                """,
                (node_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_node(row)

    def search_nodes(
        self,
        name: str,
    ) -> list[KnowledgeNode]:
        """Search graph nodes by name."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM nodes
                WHERE name LIKE ?
                ORDER BY name
                """,
                (f"%{name}%",),
            ).fetchall()

        return [
            self._row_to_node(row)
            for row in rows
        ]

    def get_outgoing_edges(
        self,
        node_id: str,
    ) -> list[KnowledgeEdge]:
        """Return relationships leaving a node."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM edges
                WHERE source_id = ?
                """,
                (node_id,),
            ).fetchall()

        return [
            self._row_to_edge(row)
            for row in rows
        ]

    def get_incoming_edges(
        self,
        node_id: str,
    ) -> list[KnowledgeEdge]:
        """Return relationships pointing to a node."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM edges
                WHERE target_id = ?
                """,
                (node_id,),
            ).fetchall()

        return [
            self._row_to_edge(row)
            for row in rows
        ]

    def clear(self) -> None:
        """Remove the current graph."""

        with self._connect() as connection:
            connection.execute("DELETE FROM edges")
            connection.execute("DELETE FROM nodes")

    @staticmethod
    def _row_to_node(
        row: sqlite3.Row,
    ) -> KnowledgeNode:
        return KnowledgeNode(
            id=row["id"],
            type=NodeType(row["type"]),
            name=row["name"],
            file_path=row["file_path"],
            line_start=row["line_start"],
            line_end=row["line_end"],
            metadata=json.loads(
                row["metadata_json"]
            ),
        )

    @staticmethod
    def _row_to_edge(
        row: sqlite3.Row,
    ) -> KnowledgeEdge:
        return KnowledgeEdge(
            source_id=row["source_id"],
            target_id=row["target_id"],
            type=EdgeType(row["type"]),
            metadata=json.loads(
                row["metadata_json"]
            ),
        )