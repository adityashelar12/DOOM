from __future__ import annotations

import difflib


class DiffGenerator:
    """Produces unified diffs for proposed or completed changes."""

    @staticmethod
    def unified(
        before: str,
        after: str,
        *,
        path: str,
    ) -> str:

        if before == after:
            return ""

        before_lines = before.splitlines(
            keepends=True
        )

        after_lines = after.splitlines(
            keepends=True
        )

        return "".join(
            difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                lineterm="\n",
            )
        )