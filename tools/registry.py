from __future__ import annotations

from pathlib import Path

from tools.filesystem import FileSystemTool
from tools.patch import PatchTool
from tools.policy import ToolPolicy
from tools.search import RepositorySearchTool


class ToolRegistry:
    """Approved tool collection for one DOOM workspace."""

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:

        self.policy = ToolPolicy(
            workspace_root
        )

        self.filesystem = FileSystemTool(
            workspace_root,
            policy=self.policy,
        )

        self.search = RepositorySearchTool(
            workspace_root,
            policy=self.policy,
        )

        self.patch = PatchTool(
            workspace_root,
            policy=self.policy,
        )

    def capabilities(
        self,
    ) -> tuple[str, ...]:
        """
        Explicit capability declaration.

        The executor can later use this instead of exposing arbitrary
        Python methods to the model.
        """

        return (
            "filesystem.read",
            "filesystem.create",
            "filesystem.write",
            "filesystem.delete",
            "search.text",
            "patch.replace",
        )