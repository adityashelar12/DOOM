from __future__ import annotations

from pathlib import Path

from workspace.config import ConfigManager
from workspace.models import ProjectConfig


class WorkspaceInitializer:
    """
    Initializes a new DOOM workspace.
    """

    DOOM_DIR = ".doom"

    def __init__(self, workspace_root: Path | str):
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        self.doom_path = self.workspace_root / self.DOOM_DIR

    def initialize(self, config: ProjectConfig) -> None:
        """
        Creates the .doom directory and initializes
        the workspace configuration.
        """

        self._create_directories()
        self._create_config(config)

    def _create_directories(self) -> None:
        """
        Creates the required directory structure.
        """

        self.doom_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        for directory in (
            "logs",
            "sessions",
        ):
            (self.doom_path / directory).mkdir(
                exist_ok=True,
            )

    def _create_config(self, config: ProjectConfig) -> None:
        """
        Creates the initial configuration file.
        """

        manager = ConfigManager(self.workspace_root)
        manager.create(config)