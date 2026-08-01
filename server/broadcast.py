from __future__ import annotations

import queue
import threading

from events.models import RunEvent


class BroadcastListener:
    """
    Buffers a run's events and fans them out to live clients.

    A browser cannot subscribe until after the run has been
    started, so anything emitted in the first moments would be
    lost to a naive pub/sub. Every event is therefore retained
    and replayed to each new subscriber, which also means a
    client that reloads mid-run still sees the whole story.

    Safe to call from the worker thread while HTTP threads
    subscribe and drain.
    """

    def __init__(self) -> None:

        self._lock = threading.Lock()
        self._events: list[RunEvent] = []
        self._subscribers: list[queue.Queue] = []
        self._finished = False

    # --------------------------------------------------
    # Producer side
    # --------------------------------------------------

    def emit(
        self,
        event: RunEvent,
    ) -> None:

        with self._lock:

            self._events.append(event)

            for subscriber in self._subscribers:
                subscriber.put(event)

    def close(self) -> None:
        """Signal that no further events will arrive."""

        with self._lock:

            self._finished = True

            for subscriber in self._subscribers:
                subscriber.put(None)

    # --------------------------------------------------
    # Consumer side
    # --------------------------------------------------

    def subscribe(self) -> queue.Queue:

        with self._lock:

            subscriber: queue.Queue = queue.Queue()

            # Replay first so ordering is preserved across the
            # boundary between history and live events.
            for event in self._events:
                subscriber.put(event)

            if self._finished:
                subscriber.put(None)
            else:
                self._subscribers.append(subscriber)

            return subscriber

    def unsubscribe(
        self,
        subscriber: queue.Queue,
    ) -> None:

        with self._lock:

            if subscriber in self._subscribers:
                self._subscribers.remove(subscriber)

    @property
    def events(self) -> list[RunEvent]:

        with self._lock:
            return list(self._events)

    @property
    def finished(self) -> bool:

        with self._lock:
            return self._finished
