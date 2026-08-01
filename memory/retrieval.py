from __future__ import annotations

import re
from pathlib import Path

from memory.database import MemoryDatabase
from memory.models import (
    MemorySearchResult,
    MemoryStatus,
    ProjectMemory,
)


class MemoryRetriever:
    """Retrieves relevant durable project memories."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:
        self.database = MemoryDatabase(
            workspace_root
        )

    def search(
        self,
        query: str,
        *,
        limit: int = 10,
    ) -> list[MemorySearchResult]:

        if limit <= 0:
            return []

        query_terms = self._tokenize(query)

        if not query_terms:
            return []

        memories = self.database.list_memories(
            status=MemoryStatus.ACTIVE
        )

        results: list[MemorySearchResult] = []

        for memory in memories:
            score = self._score(
                memory,
                query_terms,
            )

            if score <= 0:
                continue

            results.append(
                MemorySearchResult(
                    memory=memory,
                    score=score,
                )
            )

        results.sort(
            key=lambda result: (
                result.score,
                result.memory.importance,
                result.memory.updated_at,
            ),
            reverse=True,
        )

        return results[:limit]

    @staticmethod
    def _score(
        memory: ProjectMemory,
        query_terms: set[str],
    ) -> float:

        content_terms = MemoryRetriever._tokenize(
            memory.content
        )

        tag_terms = {
            tag.lower()
            for tag in memory.tags
        }

        content_matches = len(
            query_terms & content_terms
        )

        tag_matches = len(
            query_terms & tag_terms
        )

        if content_matches == 0 and tag_matches == 0:
            return 0.0

        return (
            content_matches * 2.0
            + tag_matches * 3.0
            + memory.importance / 10.0
        )

    @staticmethod
    def _tokenize(
        text: str,
    ) -> set[str]:

        return {
            token.lower()
            for token in re.findall(
                r"[A-Za-z0-9_]+",
                text,
            )
            if len(token) > 1
        }