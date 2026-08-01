from __future__ import annotations

from pathlib import Path

from orchestrator.models import RunResult
from orchestrator.orchestrator import Orchestrator

from runtime.models import (
    RuntimeContext,
    RuntimeStatus,
)
from runtime.state import (
    RuntimeStateMachine,
)

from session.session import SessionEngine


class AgentRuntime:
    """
    High-level runtime for the DOOM agent.

    The runtime owns lifecycle only.

    Planning, execution, validation,
    recovery and persistence remain
    delegated to the existing components.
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

        if not self.workspace.is_dir():
            raise NotADirectoryError(
                f"Workspace does not exist: "
                f"{self.workspace}"
            )

        self._state = (
            RuntimeStateMachine()
        )

        self.session = SessionEngine(
            self.workspace,
            orchestrator=orchestrator,
        )

    # --------------------------------------------------
    # Properties
    # --------------------------------------------------

    @property
    def context(self) -> RuntimeContext:
        return self._state.context

    @property
    def status(self) -> RuntimeStatus:
        return self._state.status

    @property
    def is_running(self) -> bool:
        return (
            self.status
            == RuntimeStatus.RUNNING
        )

    # --------------------------------------------------
    # Lifecycle
    # --------------------------------------------------

    def start(self) -> None:

        if (
            self.status
            != RuntimeStatus.IDLE
        ):
            return

        self._state.transition(
            RuntimeStatus.INITIALIZING
        )

        self.context.session = (
            self.session.session
        )

        self._state.transition(
            RuntimeStatus.READY
        )

    def stop(self) -> None:

        if (
            self.status
            == RuntimeStatus.STOPPED
        ):
            return

        self.session.save()

        self._state.stop()

    # --------------------------------------------------
    # Execution
    # --------------------------------------------------

    def run(
        self,
        objective: str,
        *,
        confirmed_steps: set[int] | None = None,
        validation_commands: list[list[str]] | None = None,
    ) -> RunResult:

        if (
            self.status
            == RuntimeStatus.IDLE
        ):
            self.start()

        if (
            self.status
            != RuntimeStatus.READY
        ):
            raise RuntimeError(
                "Runtime is not ready."
            )

        self.context.current_objective = (
            objective
        )

        self._state.transition(
            RuntimeStatus.RUNNING
        )

        try:

            result = self.session.run(
                objective,
                confirmed_steps=confirmed_steps,
                validation_commands=validation_commands,
            )

            self.context.last_run = (
                result
            )

            self.context.session = (
                self.session.session
            )

            return result

        finally:

            self._state.transition(
                RuntimeStatus.READY
            )