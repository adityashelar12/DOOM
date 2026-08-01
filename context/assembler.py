from __future__ import annotations

from pathlib import Path

from context.budget import ContextBudget
from context.models import ContextPackage
from context.selector import ContextSelector


class ContextAssembler:
    """Builds a bounded context package for one task."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        max_tokens: int = ContextBudget.DEFAULT_BUDGET,
    ) -> None:

        self.selector = ContextSelector(
            workspace_root
        )

        self.budget = ContextBudget(
            max_tokens=max_tokens
        )

    def assemble(
        self,
        task: str,
    ) -> ContextPackage:

        task = task.strip()

        if not task:
            raise ValueError(
                "Task cannot be empty."
            )

        candidates = self.selector.select(
            task
        )

        selected, used, truncated = (
            self.budget.fit(
                candidates
            )
        )

        return ContextPackage(
            task=task,
            items=selected,
            estimated_tokens=used,
            budget_tokens=self.budget.max_tokens,
            truncated=truncated,
        )