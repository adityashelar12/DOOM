from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from uuid6 import uuid7

from workspace.exceptions import RegistryError


class RegistryManager:
    """
    Manages the global DOOM workspace registry.
    """

    CONFIG_DIR = ".config"
    APP_DIR = "doom"
    REGISTRY_FILE = "registry.json"

    def __init__(self) -> None:
        self.registry_dir = (
            Path.home()
            / self.CONFIG_DIR
            / self.APP_DIR
        )

        self.registry_path = (
            self.registry_dir
            / self.REGISTRY_FILE
        )

        self._ensure_registry()

    def register(
        self,
        name: str,
        workspace_path: Path | str,
    ) -> dict:
        """
        Register a workspace.
        """

        workspace_path = (
            Path(workspace_path)
            .expanduser()
            .resolve()
        )

        registry = self.load()

        for project in registry["projects"]:
            if project["path"] == str(workspace_path):
                return project

        project = {
            "id": str(uuid7()),
            "name": name,
            "path": str(workspace_path),
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "last_opened": None,
            "status": "active",
        }

        registry["projects"].append(project)

        self.save(registry)

        return project

    def load(self) -> dict:
        """
        Load registry.
        """

        with self.registry_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            return json.load(file)

    def save(
        self,
        registry: dict,
    ) -> None:
        """
        Save registry.
        """

        with self.registry_path.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                registry,
                file,
                indent=4,
            )

    def list_projects(self) -> list[dict]:
        """
        Return all registered projects.
        """

        return self.load()["projects"]

    def exists(
        self,
        workspace_path: Path | str,
    ) -> bool:
        """
        Check if a workspace is registered.
        """

        workspace_path = str(
            Path(workspace_path)
            .expanduser()
            .resolve()
        )

        registry = self.load()

        return any(
            project["path"] == workspace_path
            for project in registry["projects"]
        )

    def remove(
        self,
        workspace_path: Path | str,
    ) -> None:
        """
        Remove a workspace from the registry.
        """

        workspace_path = str(
            Path(workspace_path)
            .expanduser()
            .resolve()
        )

        registry = self.load()

        registry["projects"] = [
            project
            for project in registry["projects"]
            if project["path"] != workspace_path
        ]

        self.save(registry)

    def _ensure_registry(self) -> None:
        """
        Create registry if missing.
        """

        self.registry_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        if not self.registry_path.exists():
            self.save(
                {
                    "projects": []
                }
            )