from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from knowledge.database import KnowledgeDatabase
from knowledge.models import (
    EdgeType,
    KnowledgeEdge,
    KnowledgeGraphSnapshot,
    KnowledgeNode,
    NodeType,
)
from knowledge.resolver import ImportResolver


class KnowledgeGraphBuilder:
    """Builds the repository knowledge graph from the Phase 4 index."""

    def __init__(
        self,
        repository_root: Path | str,
    ) -> None:
        self.root = (
            Path(repository_root)
            .expanduser()
            .resolve()
        )

        self.index_path = (
            self.root
            / ".doom"
            / "index.db"
        )

        if not self.index_path.is_file():
            raise FileNotFoundError(
                f"Repository index not found: {self.index_path}"
            )

        self.database = KnowledgeDatabase(self.root)
        self.resolver = ImportResolver(self.root)

    def build(self) -> KnowledgeGraphSnapshot:
        """Rebuild the deterministic knowledge graph."""

        nodes: dict[str, KnowledgeNode] = {}
        edges: dict[
            tuple[str, str, EdgeType],
            KnowledgeEdge,
        ] = {}

        files = self._load_files()
        symbols = self._load_symbols()

        # ----------------------------------------------
        # FILE NODES
        # ----------------------------------------------

        for file in files:
            file_id = self._file_id(file["path"])

            nodes[file_id] = KnowledgeNode(
                id=file_id,
                type=NodeType.FILE,
                name=Path(file["path"]).name,
                file_path=file["path"],
                metadata={
                    "language": file["language"] or "",
                    "kind": file["kind"],
                },
            )

        # ----------------------------------------------
        # SYMBOL NODES + CONTAINS EDGES
        # ----------------------------------------------

        for symbol in symbols:
            file_path = symbol["path"]
            file_id = self._file_id(file_path)

            qualified_name = self._qualified_symbol_name(
                symbol["name"],
                symbol["parent"],
            )

            symbol_id = self._symbol_id(
                file_path,
                qualified_name,
            )

            node_type = self._symbol_node_type(
                symbol["kind"]
            )

            nodes[symbol_id] = KnowledgeNode(
                id=symbol_id,
                type=node_type,
                name=qualified_name,
                file_path=file_path,
                line_start=symbol["line_start"],
                line_end=symbol["line_end"],
            )

            edge = KnowledgeEdge(
                source_id=file_id,
                target_id=symbol_id,
                type=EdgeType.CONTAINS,
            )

            edges[
                (
                    edge.source_id,
                    edge.target_id,
                    edge.type,
                )
            ] = edge

        # ----------------------------------------------
        # INTERNAL IMPORT EDGES
        # ----------------------------------------------

        for file in files:
            source_id = self._file_id(file["path"])

            imports = json.loads(
                file["imports_json"]
            )

            for import_name in imports:
                resolved = self.resolver.resolve(
                    import_name,
                    source_file=file["path"],
                )

                if resolved is None:
                    continue

                target_id = self._file_id(
                    str(resolved)
                )

                if target_id not in nodes:
                    continue

                edge = KnowledgeEdge(
                    source_id=source_id,
                    target_id=target_id,
                    type=EdgeType.IMPORTS,
                    metadata={
                        "import": import_name,
                    },
                )

                edges[
                    (
                        edge.source_id,
                        edge.target_id,
                        edge.type,
                    )
                ] = edge

        snapshot = KnowledgeGraphSnapshot(
            nodes=list(nodes.values()),
            edges=list(edges.values()),
        )

        self._persist(snapshot)

        return snapshot

    def _persist(
        self,
        snapshot: KnowledgeGraphSnapshot,
    ) -> None:
        """Replace the persisted graph with the new snapshot."""

        self.database.clear()

        for node in snapshot.nodes:
            self.database.upsert_node(node)

        for edge in snapshot.edges:
            self.database.upsert_edge(edge)

    def _load_files(self) -> list[sqlite3.Row]:
        """Load indexed repository files."""

        connection = sqlite3.connect(
            self.index_path
        )

        connection.row_factory = sqlite3.Row

        try:
            return connection.execute(
                """
                SELECT
                    path,
                    language,
                    kind,
                    imports_json
                FROM files
                ORDER BY path
                """
            ).fetchall()
        finally:
            connection.close()

    def _load_symbols(self) -> list[sqlite3.Row]:
        """Load symbols together with their owning file paths."""

        connection = sqlite3.connect(
            self.index_path
        )

        connection.row_factory = sqlite3.Row

        try:
            return connection.execute(
                """
                SELECT
                    files.path,
                    symbols.name,
                    symbols.kind,
                    symbols.line_start,
                    symbols.line_end,
                    symbols.parent
                FROM symbols
                JOIN files
                    ON files.id = symbols.file_id
                ORDER BY files.path, symbols.line_start
                """
            ).fetchall()
        finally:
            connection.close()

    @staticmethod
    def _file_id(
        file_path: str,
    ) -> str:
        return f"file:{file_path}"

    @staticmethod
    def _symbol_id(
        file_path: str,
        qualified_name: str,
    ) -> str:
        return (
            f"symbol:{file_path}:"
            f"{qualified_name}"
        )

    @staticmethod
    def _qualified_symbol_name(
        name: str,
        parent: str | None,
    ) -> str:
        if parent:
            return f"{parent}.{name}"

        return name

    @staticmethod
    def _symbol_node_type(
        kind: str,
    ) -> NodeType:
        mapping = {
            "class": NodeType.CLASS,
            "function": NodeType.FUNCTION,
            "method": NodeType.METHOD,
        }

        return mapping.get(
            kind,
            NodeType.FUNCTION,
        )