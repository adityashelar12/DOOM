from __future__ import annotations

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

    def __init__(self) -> None:
        self._status = RunStatus.CREATED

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

        self._status = new_status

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