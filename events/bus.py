from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol

from events.models import RunEvent, RunEventKind


class RunListener(Protocol):
    """Anything that can observe a run."""

    def emit(
        self,
        event: RunEvent,
    ) -> None:
        ...


class NullListener:
    """
    Discards every event.

    The default everywhere, so observation stays opt-in and an
    unobserved run behaves exactly as it did before.
    """

    def emit(
        self,
        event: RunEvent,
    ) -> None:
        return None


class RecordingListener:
    """
    Retains events in order.

    Used by the deterministic phase test and by the server,
    which buffers events so a client connecting mid-run still
    receives everything that already happened.
    """

    def __init__(self) -> None:
        self.events: list[RunEvent] = []

    def emit(
        self,
        event: RunEvent,
    ) -> None:
        self.events.append(event)

    @property
    def kinds(self) -> list[RunEventKind]:
        return [
            event.kind
            for event in self.events
        ]

    @property
    def statuses(self) -> list[str]:
        return [
            event.status
            for event in self.events
            if event.status is not None
        ]


class RunEventEmitter:
    """
    Stamps events with a monotonic sequence and forwards them.

    Sequencing lives here rather than in the listener so that
    ordering holds regardless of transport. A client that
    reconnects mid-run reconciles by sequence number instead of
    guessing from timestamps.
    """

    def __init__(
        self,
        run_id: str,
        listener: RunListener | None = None,
    ) -> None:

        self.run_id = run_id

        self.listener = (
            listener
            if listener is not None
            else NullListener()
        )

        self._sequence = 0

    @property
    def sequence(self) -> int:
        return self._sequence

    def emit(
        self,
        kind: RunEventKind,
        *,
        status: str | None = None,
        message: str = "",
        payload: dict[str, Any] | None = None,
    ) -> RunEvent:

        event = RunEvent(
            run_id=self.run_id,
            sequence=self._sequence,
            timestamp=datetime.now(UTC),
            kind=kind,
            status=status,
            message=message,
            payload=dict(
                payload or {}
            ),
        )

        self._sequence += 1

        self.listener.emit(event)

        return event
