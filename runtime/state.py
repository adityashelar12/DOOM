from __future__ import annotations

from runtime.models import RuntimeContext, RuntimeStatus


class InvalidRuntimeTransition(RuntimeError):
    """
    Raised when an invalid runtime lifecycle transition
    is attempted.
    """


class RuntimeStateMachine:
    """
    Controls the lifecycle of the DOOM agent runtime.

    The runtime is intentionally conservative.

    Every transition must be explicitly valid.
    """

    _TRANSITIONS = {
        RuntimeStatus.IDLE: {
            RuntimeStatus.INITIALIZING,
        },
        RuntimeStatus.INITIALIZING: {
            RuntimeStatus.READY,
            RuntimeStatus.STOPPED,
        },
        RuntimeStatus.READY: {
            RuntimeStatus.RUNNING,
            RuntimeStatus.STOPPED,
        },
        RuntimeStatus.RUNNING: {
            RuntimeStatus.READY,
            RuntimeStatus.STOPPED,
        },
        RuntimeStatus.STOPPED: set(),
    }

    def __init__(self) -> None:

        self._context = RuntimeContext()

    # --------------------------------------------------
    # Properties
    # --------------------------------------------------

    @property
    def context(self) -> RuntimeContext:
        return self._context

    @property
    def status(self) -> RuntimeStatus:
        return self._context.status

    # --------------------------------------------------
    # State transitions
    # --------------------------------------------------

    def transition(
        self,
        status: RuntimeStatus,
    ) -> None:

        if status == self.status:
            return

        allowed = self._TRANSITIONS[
            self.status
        ]

        if status not in allowed:
            raise InvalidRuntimeTransition(
                (
                    f"Illegal runtime transition "
                    f"{self.status.value!r} -> "
                    f"{status.value!r}"
                )
            )

        self._context.status = status

    def stop(self) -> None:

        if self.status != RuntimeStatus.STOPPED:
            self.transition(
                RuntimeStatus.STOPPED
            )

    def reset(self) -> None:

        self._context = RuntimeContext()