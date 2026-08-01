from __future__ import annotations

from context.models import ContextItem


class ContextBudget:
    """Controls how much information may enter LLM working context."""

    DEFAULT_BUDGET = 12_000

    def __init__(
        self,
        max_tokens: int = DEFAULT_BUDGET,
    ) -> None:

        if max_tokens <= 0:
            raise ValueError(
                "max_tokens must be greater than zero."
            )

        self.max_tokens = max_tokens

    @staticmethod
    def estimate_tokens(
        text: str,
    ) -> int:
        """
        Fast tokenizer-independent approximation.

        Roughly four characters per token for code/English.
        Exact model tokenization can replace this later.
        """

        if not text:
            return 0

        return max(
            1,
            (len(text) + 3) // 4,
        )

    def fit(
        self,
        items: list[ContextItem],
    ) -> tuple[
        list[ContextItem],
        int,
        bool,
    ]:
        """Select highest-value items within the context budget."""

        ranked = sorted(
            items,
            key=lambda item: (
                item.priority,
                item.relevance,
            ),
            reverse=True,
        )

        selected: list[ContextItem] = []
        used = 0
        truncated = False

        for item in ranked:
            tokens = (
                item.estimated_tokens
                or self.estimate_tokens(
                    item.content
                )
            )

            if used + tokens > self.max_tokens:
                truncated = True
                continue

            selected.append(
                item.model_copy(
                    update={
                        "estimated_tokens": tokens
                    }
                )
            )

            used += tokens

        return selected, used, truncated