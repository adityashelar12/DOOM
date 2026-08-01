from __future__ import annotations

from pathlib import Path

from workspace.config import ConfigManager
from workspace.initializer import WorkspaceInitializer
from workspace.models import ProjectConfig


class WorkspaceManager:
    """
    Public interface for managing a DOOM workspace.
    """

    def __init__(self, workspace_root: Path | str):
        self.workspace_root = Path(workspace_root).expanduser().resolve()

        self.config = ConfigManager(self.workspace_root)
        self.initializer = WorkspaceInitializer(self.workspace_root)

    def initialize(self, config: ProjectConfig) -> None:
        """
        Initializes a new DOOM workspace.
        """

        self.initializer.initialize(config)

    def exists(self) -> bool:
        """
        Returns True if the workspace has been initialized.
        """

        return self.config.exists()

    def load_config(self) -> ProjectConfig:
        """
        Loads the project configuration.
        """

        return self.config.load()

    def save_config(self, config: ProjectConfig) -> None:
        """
        Saves the project configuration.
        """

        self.config.save(config)

    def update_config(self, **kwargs) -> ProjectConfig:
        """
        Updates the project configuration.
        """

        return self.config.update(**kwargs)