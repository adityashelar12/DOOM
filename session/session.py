from __future__ import annotations
from session.models import SessionSummary
from datetime import UTC, datetime
from pathlib import Path

from orchestrator.models import RunResult
from orchestrator.orchestrator import Orchestrator

from session.history import SessionHistory
from session.memory import MemoryEngine
from session.models import (
    SessionResult,
    SessionRun,
    SessionStatus,
)


class SessionEngine:
    """
    Coordinates persistent engineering sessions.

    Responsibilities:

    - Create or resume sessions
    - Execute orchestrator runs
    - Update engineering memory
    - Persist session state
    """

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        orchestrator: Orchestrator,
    ) -> None:

        self.workspace = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.orchestrator = orchestrator

        self.history = SessionHistory(
            self.workspace
        )

        if self.history.exists():
            self.session = self.history.load()
        else:
            self.session = self.history.create()

        self.memory = MemoryEngine(
            self.session.memory
        )

    # --------------------------------------------------
    # Session lifecycle
    # --------------------------------------------------

    @property
    def session_id(self) -> str:
        return self.session.session_id

    @property
    def status(self) -> SessionStatus:
        return self.session.status

    def close(self) -> None:

        self.session.status = (
            SessionStatus.CLOSED
        )

        self.session.updated_at = (
            datetime.now(UTC)
        )

        self.history.save(
            self.session
        )

    def save(self) -> None:

        self.session.updated_at = (
            datetime.now(UTC)
        )

        self.history.save(
            self.session
        )

    def reload(self) -> SessionResult:

        self.session = (
            self.history.load()
        )

        self.memory = MemoryEngine(
            self.session.memory
        )

        return self.session

    # --------------------------------------------------
    # Runs
    # --------------------------------------------------

    def run(
        self,
        objective: str,
        *,
        confirmed_steps: set[int] | None = None,
        validation_commands: list[list[str]] | None = None,
    ) -> RunResult:

        result = self.orchestrator.run(
            objective,
            confirmed_steps=confirmed_steps,
            validation_commands=validation_commands,
        )

        session_run = (
            self.memory.record_run(
                result
            )
        )

        self.session.runs.append(
            session_run
        )

        self.session.updated_at = (
            datetime.now(UTC)
        )

        self.history.save(
            self.session
        )

        return result

    # --------------------------------------------------
    # Memory helpers
    # --------------------------------------------------

    def add_todo(
        self,
        description: str,
    ) -> None:

        self.memory.add_todo(
            description
        )

        self.save()

    def add_decision(
        self,
        title: str,
        description: str,
    ) -> None:

        self.memory.add_decision(
            title,
            description,
        )

        self.save()

    # --------------------------------------------------
    # Queries
    # --------------------------------------------------

    @property
    def total_runs(self) -> int:
        return len(
            self.session.runs
        )

    @property
    def successful_runs(self) -> int:
        return (
            self.session.memory
            .successful_runs
        )

    @property
    def failed_runs(self) -> int:
        return (
            self.session.memory
            .failed_runs
        )

    @property
    def completed_objectives(
        self,
    ) -> list[str]:

        return (
            self.memory
            .completed_objectives
        )

    @property
    def modified_files(
        self,
    ) -> list[str]:

        return (
            self.memory
            .modified_files
        )

    @property
    def outstanding_todos(
        self,
    ):
        return (
            self.memory
            .outstanding_todos
        )

    @property
    def completed_todos(
        self,
    ):
        return (
            self.memory
            .completed_todos
        )

    # --------------------------------------------------
    # Session summary
    # --------------------------------------------------

    def summary(self) -> SessionSummary:

        return SessionSummary(
    session_id=self.session.session_id,
    status=self.session.status,
    started_at=self.session.started_at,
    updated_at=self.session.updated_at,
    total_runs=len(self.session.runs),
    successful_runs=self.session.memory.successful_runs,
    failed_runs=self.session.memory.failed_runs,
)