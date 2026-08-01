from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from knowledge.database import KnowledgeDatabase
from knowledge.models import (
    EdgeType,
    KnowledgeEdge,
    KnowledgeNode,
)


@dataclass(frozen=True, slots=True)
class GraphTraversalResult:
    """Result of traversing the knowledge graph."""

    nodes: tuple[KnowledgeNode, ...]
    edges: tuple[KnowledgeEdge, ...]


class KnowledgeGraph:
    """High-level query and traversal API for the knowledge graph."""

    def __init__(
        self,
        database: KnowledgeDatabase,
    ) -> None:
        self.database = database

    def get_node(
        self,
        node_id: str,
    ) -> KnowledgeNode | None:
        """Retrieve one graph node."""

        return self.database.get_node(node_id)

    def search(
        self,
        name: str,
    ) -> list[KnowledgeNode]:
        """Search nodes by name."""

        return self.database.search_nodes(name)

    def neighbors(
        self,
        node_id: str,
        *,
        edge_type: EdgeType | None = None,
        incoming: bool = False,
    ) -> list[KnowledgeNode]:
        """
        Return directly connected nodes.

        By default follows outgoing edges.
        """

        edges = (
            self.database.get_incoming_edges(node_id)
            if incoming
            else self.database.get_outgoing_edges(node_id)
        )

        if edge_type is not None:
            edges = [
                edge
                for edge in edges
                if edge.type == edge_type
            ]

        result: list[KnowledgeNode] = []

        for edge in edges:
            target_id = (
                edge.source_id
                if incoming
                else edge.target_id
            )

            node = self.database.get_node(target_id)

            if node is not None:
                result.append(node)

        return result

    def traverse(
        self,
        start_id: str,
        *,
        max_depth: int = 2,
        edge_types: set[EdgeType] | None = None,
    ) -> GraphTraversalResult:
        """
        Breadth-first traversal from one graph node.

        max_depth prevents uncontrolled graph expansion.
        """

        if max_depth < 0:
            raise ValueError(
                "max_depth cannot be negative."
            )

        start_node = self.database.get_node(start_id)

        if start_node is None:
            return GraphTraversalResult(
                nodes=(),
                edges=(),
            )

        visited: set[str] = {start_id}

        discovered_nodes: list[KnowledgeNode] = [
            start_node
        ]

        discovered_edges: list[KnowledgeEdge] = []

        queue: deque[tuple[str, int]] = deque(
            [(start_id, 0)]
        )

        while queue:
            current_id, depth = queue.popleft()

            if depth >= max_depth:
                continue

            edges = self.database.get_outgoing_edges(
                current_id
            )

            for edge in edges:
                if (
                    edge_types is not None
                    and edge.type not in edge_types
                ):
                    continue

                discovered_edges.append(edge)

                if edge.target_id in visited:
                    continue

                target = self.database.get_node(
                    edge.target_id
                )

                if target is None:
                    continue

                visited.add(edge.target_id)
                discovered_nodes.append(target)

                queue.append(
                    (
                        edge.target_id,
                        depth + 1,
                    )
                )

        return GraphTraversalResult(
            nodes=tuple(discovered_nodes),
            edges=tuple(discovered_edges),
        )