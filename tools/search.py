from __future__ import annotations

from pathlib import Path

from tools.models import SearchMatch
from tools.policy import ToolPolicy


class RepositorySearchTool:
    """Deterministic text search constrained to the workspace."""

    DEFAULT_LIMIT = 100

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        policy: ToolPolicy | None = None,
    ) -> None:

        self.policy = (
            policy
            if policy is not None
            else ToolPolicy(workspace_root)
        )

        self.root = self.policy.root

    def search(
        self,
        query: str,
        *,
        limit: int = DEFAULT_LIMIT,
        case_sensitive: bool = False,
    ) -> list[SearchMatch]:

        query = query.strip()

        if not query or limit <= 0:
            return []

        needle = (
            query
            if case_sensitive
            else query.lower()
        )

        matches: list[SearchMatch] = []

        for path in self.root.rglob("*"):
            if len(matches) >= limit:
                break

            if not path.is_file():
                continue

            try:
                relative = path.relative_to(
                    self.root
                )

                if any(
                    part in self.policy.PROTECTED_PARTS
                    for part in relative.parts
                ):
                    continue

                self.policy.validate_read_size(
                    path
                )

                if self._looks_binary(path):
                    continue

                with path.open(
                    "r",
                    encoding="utf-8",
                    errors="replace",
                ) as file:

                    for line_number, line in enumerate(
                        file,
                        start=1,
                    ):
                        haystack = (
                            line
                            if case_sensitive
                            else line.lower()
                        )

                        column = haystack.find(
                            needle
                        )

                        if column == -1:
                            continue

                        matches.append(
                            SearchMatch(
                                path=relative.as_posix(),
                                line=line_number,
                                column=column + 1,
                                text=line.rstrip(
                                    "\r\n"
                                ),
                            )
                        )

                        if len(matches) >= limit:
                            break

            except OSError:
                continue

        return matches

    @staticmethod
    def _looks_binary(
        path: Path,
    ) -> bool:

        try:
            with path.open("rb") as file:
                sample = file.read(4096)

        except OSError:
            return True

        return b"\x00" in sample