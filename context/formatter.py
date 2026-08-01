from __future__ import annotations

from context.models import (
    ContextItemType,
    ContextPackage,
)


class ContextFormatter:
    """Formats a context package into LLM-ready text."""

    SECTION_NAMES = {
        ContextItemType.PROJECT_DNA: "PROJECT DNA",
        ContextItemType.MEMORY: "RELEVANT MEMORY",
        ContextItemType.SYMBOL: "RELEVANT SYMBOL",
        ContextItemType.SOURCE: "SOURCE CODE",
    }

    @classmethod
    def format(
        cls,
        package: ContextPackage,
    ) -> str:

        sections: list[str] = [
            "# DOOM TASK",
            package.task,
        ]

        grouped: dict[
            ContextItemType,
            list[str],
        ] = {}

        for item in package.items:
            grouped.setdefault(
                item.type,
                [],
            ).append(
                item.content
            )

        order = (
            ContextItemType.PROJECT_DNA,
            ContextItemType.MEMORY,
            ContextItemType.SYMBOL,
            ContextItemType.SOURCE,
        )

        for item_type in order:
            contents = grouped.get(
                item_type
            )

            if not contents:
                continue

            title = cls.SECTION_NAMES[
                item_type
            ]

            sections.append(
                f"# {title}"
            )

            sections.append(
                "\n\n".join(contents)
            )

        sections.extend(
            [
                "# CONTEXT METADATA",
                (
                    f"Estimated tokens: "
                    f"{package.estimated_tokens}/"
                    f"{package.budget_tokens}\n"
                    f"Truncated: "
                    f"{package.truncated}"
                ),
            ]
        )

        return "\n\n".join(
            sections
        )