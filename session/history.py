from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from session.models import SessionResult


class SessionHistory:
    """
    Persistent storage layer for SessionResult.

    Layout:

    .doom/
        session/
            current.json
            history/
                000001.json
                000002.json
                ...
    """

    CURRENT_FILE = "current.json"

    HISTORY_DIR = "history"

    def __init__(
        self,
        workspace_root: Path | str,
    ) -> None:

        self.workspace = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.session_dir = (
            self.workspace
            / ".doom"
            / "session"
        )

        self.history_dir = (
            self.session_dir
            / self.HISTORY_DIR
        )

        self.current_file = (
            self.session_dir
            / self.CURRENT_FILE
        )

        self.session_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.history_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ----------------------------------------------------
    # Load
    # ----------------------------------------------------

    def exists(self) -> bool:
        return self.current_file.exists()

    def load(self) -> SessionResult:

        if not self.exists():
            raise FileNotFoundError(
                "No active session exists."
            )

        data = json.loads(
            self.current_file.read_text(
                encoding="utf-8"
            )
        )

        return SessionResult.model_validate(
            data
        )

    # ----------------------------------------------------
    # Save
    # ----------------------------------------------------

    def save(
        self,
        session: SessionResult,
    ) -> None:

        session.updated_at = (
            datetime.now(UTC)
        )

        payload = (
            session.model_dump(
                mode="json"
            )
        )

        tmp = (
            self.current_file.with_suffix(
                ".tmp"
            )
        )

        tmp.write_text(
            json.dumps(
                payload,
                indent=2,
            ),
            encoding="utf-8",
        )

        tmp.replace(
            self.current_file
        )

        self._archive()

    # ----------------------------------------------------
    # Create
    # ----------------------------------------------------

    def create(
        self,
    ) -> SessionResult:

        session = SessionResult()

        self.save(
            session
        )

        return session

    # ----------------------------------------------------
    # Archive
    # ----------------------------------------------------

    def _archive(
        self,
    ) -> None:

        history = sorted(
            self.history_dir.glob(
                "*.json"
            )
        )

        filename = (
            f"{len(history)+1:06d}.json"
        )

        shutil.copy2(
            self.current_file,
            self.history_dir / filename,
        )

    # ----------------------------------------------------
    # Delete
    # ----------------------------------------------------

    def delete(
        self,
    ) -> None:

        if self.current_file.exists():
            self.current_file.unlink()

    # ----------------------------------------------------
    # Utility
    # ----------------------------------------------------

    def list_history(
        self,
    ) -> list[Path]:

        return sorted(
            self.history_dir.glob(
                "*.json"
            )
        )

    def latest_archive(
        self,
    ) -> Path | None:

        history = self.list_history()

        if not history:
            return None

        return history[-1]