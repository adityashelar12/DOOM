from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from workspace.models import ProjectConfig


class ConfigManager:
    """
    Handles reading, writing and validating
    the DOOM project configuration.
    """

    CONFIG_DIR = ".doom"
    CONFIG_FILE = "config.json"

    def __init__(self, workspace_root: Path | str):
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        self.config_path = (
            self.workspace_root
            / self.CONFIG_DIR
            / self.CONFIG_FILE
        )

    def exists(self) -> bool:
        return self.config_path.exists()

    def create(self, config: ProjectConfig) -> ProjectConfig:
        """
        Creates a new configuration file.
        """

        self.config_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.save(config)

        return config

    def load(self) -> ProjectConfig:
        """
        Loads configuration from disk.
        """

        with self.config_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)

        return ProjectConfig.model_validate(data)

    def save(self, config: ProjectConfig) -> None:
        """
        Saves configuration to disk.
        """

        with self.config_path.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                config.model_dump(mode="json"),
                file,
                indent=4,
            )

    def update(self, **kwargs) -> ProjectConfig:
        """
        Updates one or more configuration fields.
        """

        config = self.load()

        for key, value in kwargs.items():
            setattr(config, key, value)

        self.validate(config)

        self.save(config)

        return config

    @staticmethod
    def validate(config: ProjectConfig) -> None:
        """
        Validates configuration.
        """

        try:
            ProjectConfig.model_validate(
                config.model_dump()
            )
        except ValidationError as exc:
            raise ValueError(
                "Invalid configuration."
            ) from exc