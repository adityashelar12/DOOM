from __future__ import annotations

from pathlib import Path

from context.budget import ContextBudget
from context.models import (
    ContextItem,
    ContextItemType,
)
from knowledge.database import KnowledgeDatabase
from knowledge.graph import KnowledgeGraph
from knowledge.models import EdgeType, KnowledgeNode
from memory.dna import ProjectDNABuilder
from memory.retrieval import MemoryRetriever


class ContextSelector:
    """Selects relevant project information for a task."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.memory = MemoryRetriever(
            self.root
        )

        self.graph = KnowledgeGraph(
            KnowledgeDatabase(self.root)
        )

        self.dna_builder = ProjectDNABuilder(
            self.root
        )

    def select(
        self,
        task: str,
        *,
        memory_limit: int = 8,
        symbol_limit: int = 8,
        graph_depth: int = 1,
    ) -> list[ContextItem]:

        items: list[ContextItem] = []

        items.extend(
            self._select_dna()
        )

        items.extend(
            self._select_memories(
                task,
                memory_limit,
            )
        )

        symbol_nodes = self._select_symbols(
            task,
            symbol_limit,
        )

        items.extend(
            self._symbol_items(
                symbol_nodes
            )
        )

        items.extend(
            self._source_items(
                symbol_nodes,
                graph_depth,
            )
        )

        return self._deduplicate(items)

    def _select_dna(
        self,
    ) -> list[ContextItem]:

        dna = self.dna_builder.build()

        sections: list[str] = []

        if dna.goals:
            sections.append(
                "Goals:\n- "
                + "\n- ".join(dna.goals)
            )

        if dna.architecture:
            sections.append(
                "Architecture:\n- "
                + "\n- ".join(dna.architecture)
            )

        if dna.decisions:
            sections.append(
                "Decisions:\n- "
                + "\n- ".join(dna.decisions)
            )

        if dna.instructions:
            sections.append(
                "Instructions:\n- "
                + "\n- ".join(dna.instructions)
            )

        if dna.lessons:
            sections.append(
                "Lessons:\n- "
                + "\n- ".join(dna.lessons)
            )

        if not sections:
            return []

        content = (
            f"Project: {dna.name}\n\n"
            + "\n\n".join(sections)
        )

        return [
            ContextItem(
                type=ContextItemType.PROJECT_DNA,
                content=content,
                source="project-dna",
                relevance=10.0,
                priority=10,
                estimated_tokens=(
                    ContextBudget.estimate_tokens(
                        content
                    )
                ),
            )
        ]

    def _select_memories(
        self,
        task: str,
        limit: int,
    ) -> list[ContextItem]:

        results = self.memory.search(
            task,
            limit=limit,
        )

        return [
            ContextItem(
                type=ContextItemType.MEMORY,
                content=result.memory.content,
                source=result.memory.id,
                relevance=result.score,
                priority=result.memory.importance,
                estimated_tokens=(
                    ContextBudget.estimate_tokens(
                        result.memory.content
                    )
                ),
            )
            for result in results
        ]

    def _select_symbols(
        self,
        task: str,
        limit: int,
    ) -> list[KnowledgeNode]:

        terms = self._task_terms(task)

        discovered: dict[
            str,
            KnowledgeNode,
        ] = {}

        for term in terms:
            for node in self.graph.search(term):
                if node.file_path is None:
                    continue

                discovered[node.id] = node

                if len(discovered) >= limit:
                    break

            if len(discovered) >= limit:
                break

        return list(
            discovered.values()
        )[:limit]

    @staticmethod
    def _symbol_items(
        nodes: list[KnowledgeNode],
    ) -> list[ContextItem]:

        items: list[ContextItem] = []

        for node in nodes:
            content = (
                f"{node.type.value}: {node.name}\n"
                f"File: {node.file_path}"
            )

            if node.line_start is not None:
                content += (
                    f"\nLines: "
                    f"{node.line_start}"
                )

                if node.line_end is not None:
                    content += (
                        f"-{node.line_end}"
                    )

            items.append(
                ContextItem(
                    type=ContextItemType.SYMBOL,
                    content=content,
                    source=node.id,
                    relevance=5.0,
                    priority=7,
                    estimated_tokens=(
                        ContextBudget.estimate_tokens(
                            content
                        )
                    ),
                )
            )

        return items

    def _source_items(
        self,
        symbol_nodes: list[KnowledgeNode],
        graph_depth: int,
    ) -> list[ContextItem]:

        file_paths: set[str] = set()

        for node in symbol_nodes:
            if node.file_path:
                file_paths.add(node.file_path)

            if graph_depth <= 0:
                continue

            file_id = (
                f"file:{node.file_path}"
                if node.file_path
                else None
            )

            if file_id is None:
                continue

            traversal = self.graph.traverse(
                file_id,
                max_depth=graph_depth,
                edge_types={
                    EdgeType.IMPORTS,
                },
            )

            for related in traversal.nodes:
                if related.file_path:
                    file_paths.add(
                        related.file_path
                    )

        items: list[ContextItem] = []

        for file_path in sorted(file_paths):
            item = self._read_source(
                file_path
            )

            if item is not None:
                items.append(item)

        return items

    def _read_source(
        self,
        relative_path: str,
    ) -> ContextItem | None:

        path = (
            self.root
            / relative_path
        ).resolve()

        try:
            path.relative_to(self.root)
        except ValueError:
            return None

        if not path.is_file():
            return None

        try:
            content = path.read_text(
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            return None

        formatted = (
            f"FILE: {relative_path}\n"
            f"{content}"
        )

        return ContextItem(
            type=ContextItemType.SOURCE,
            content=formatted,
            source=relative_path,
            relevance=4.0,
            priority=6,
            estimated_tokens=(
                ContextBudget.estimate_tokens(
                    formatted
                )
            ),
        )

    @staticmethod
    def _task_terms(
        task: str,
    ) -> list[str]:

        cleaned = (
            task.replace("/", " ")
            .replace("\\", " ")
            .replace(".", " ")
            .replace(":", " ")
        )

        terms = [
            term.strip()
            for term in cleaned.split()
            if len(term.strip()) >= 3
        ]

        # Prefer longer/more specific terms.
        return sorted(
            set(terms),
            key=len,
            reverse=True,
        )

    @staticmethod
    def _deduplicate(
        items: list[ContextItem],
    ) -> list[ContextItem]:

        result: list[ContextItem] = []
        seen: set[
            tuple[ContextItemType, str | None]
        ] = set()

        for item in items:
            key = (
                item.type,
                item.source,
            )

            if key in seen:
                continue

            seen.add(key)
            result.append(item)

        return result