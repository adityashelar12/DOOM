from __future__ import annotations

from events.bus import RunEventEmitter
from events.models import RunEventKind

from orchestrator.models import RunStatus


class InvalidRunTransition(RuntimeError):
    """An illegal orchestrator state transition was attempted."""


class RunStateMachine:
    """
    Small deterministic lifecycle controller.

    The orchestrator is the only component expected to own this state.
    """

    ALLOWED: dict[
        RunStatus,
        frozenset[RunStatus],
    ] = {
        RunStatus.CREATED: frozenset(
            {
                RunStatus.PLANNING,
                RunStatus.FAILED,
            }
        ),

        RunStatus.PLANNING: frozenset(
            {
                RunStatus.PLANNED,
                RunStatus.FAILED,
            }
        ),

        RunStatus.PLANNED: frozenset(
            {
                RunStatus.SNAPSHOTTED,
                RunStatus.EXECUTING,
                RunStatus.FAILED,
            }
        ),

        RunStatus.SNAPSHOTTED: frozenset(
            {
                RunStatus.EXECUTING,
                RunStatus.FAILED,
            }
        ),

        RunStatus.EXECUTING: frozenset(
            {
                RunStatus.VALIDATING,
                RunStatus.FAILED,
            }
        ),

        RunStatus.VALIDATING: frozenset(
            {
                RunStatus.RECOVERING,
                RunStatus.COMPLETED,
                RunStatus.FAILED,
            }
        ),

        RunStatus.RECOVERING: frozenset(
            {
                RunStatus.COMPLETED,
                RunStatus.FAILED,
            }
        ),

        RunStatus.COMPLETED: frozenset(),

        RunStatus.FAILED: frozenset(),
    }

    def __init__(
        self,
        *,
        emitter: RunEventEmitter | None = None,
    ) -> None:

        self._status = RunStatus.CREATED

        # Optional by design. Without an emitter the machine
        # behaves exactly as before, so observation never
        # changes orchestration.
        self._emitter = emitter

    @property
    def status(self) -> RunStatus:
        return self._status

    def transition(
        self,
        new_status: RunStatus,
    ) -> RunStatus:

        if new_status not in self.ALLOWED[self._status]:
            raise InvalidRunTransition(
                f"Illegal run transition: "
                f"{self._status.value} -> "
                f"{new_status.value}"
            )

        previous = self._status

        self._status = new_status

        if self._emitter is not None:
            self._emitter.emit(
                RunEventKind.STAGE_CHANGED,
                status=new_status.value,
                message=(
                    f"{previous.value} -> "
                    f"{new_status.value}"
                ),
            )

        return self._status

    def fail(self) -> RunStatus:
        if self._status in {
            RunStatus.COMPLETED,
            RunStatus.FAILED,
        }:
            return self._status

        return self.transition(
            RunStatus.FAILED
        )