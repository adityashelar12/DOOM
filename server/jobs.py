from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from executor.executor import Executor
from orchestrator.orchestrator import Orchestrator
from planner.llm import OllamaLLMClient
from planner.planner import Planner
from runtime.runtime import AgentRuntime
from server.broadcast import BroadcastListener
from validator.recovery import RecoveryEngine
from validator.validator import ValidationEngine


@dataclass
class Job:
    """
    One unit of engine work the UI can follow.

    The job id is issued by the server before the engine starts,
    because the browser needs somewhere to subscribe immediately.
    The orchestrator's own run id arrives later on the events.
    """

    job_id: str
    objective: str
    created_at: datetime

    broadcast: BroadcastListener = field(
        default_factory=BroadcastListener
    )

    status: str = "running"
    result: dict[str, Any] | None = None
    error: str | None = None

    def summary(self) -> dict[str, Any]:

        return {
            "job_id": self.job_id,
            "objective": self.objective,
            "created_at": (
                self.created_at.isoformat()
            ),
            "status": self.status,
            "result": self.result,
            "error": self.error,
        }


class JobManager:
    """
    Starts engine work on worker threads and tracks it.

    The event bus is the only channel out of a running job, so
    the HTTP layer never reaches into the engine.
    """

    def __init__(
        self,
        root: Path,
    ) -> None:

        self.root = root
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}

    # --------------------------------------------------
    # Composition
    # --------------------------------------------------

    def build_orchestrator(
        self,
        *,
        model: str,
        context_tokens: int,
        listener: BroadcastListener,
    ) -> Orchestrator:

        llm = OllamaLLMClient(
            model=model
        )

        return Orchestrator(
            self.root,
            planner=Planner(
                self.root,
                llm=llm,
                context_tokens=context_tokens,
            ),
            executor=Executor(
                self.root,
                llm=llm,
            ),
            validator=ValidationEngine(
                self.root
            ),
            recovery=RecoveryEngine(
                self.root,
                llm=llm,
                max_repair_attempts=3,
            ),
            listener=listener,
        )

    # --------------------------------------------------
    # Lifecycle
    # --------------------------------------------------

    def start_run(
        self,
        objective: str,
        *,
        model: str,
        context_tokens: int,
        confirmed_steps: set[int] | None = None,
    ) -> Job:

        job = Job(
            job_id=str(uuid4()),
            objective=objective,
            created_at=datetime.now(UTC),
        )

        with self._lock:
            self._jobs[job.job_id] = job

        thread = threading.Thread(
            target=self._run,
            args=(job,),
            kwargs={
                "model": model,
                "context_tokens": context_tokens,
                "confirmed_steps": confirmed_steps,
            },
            daemon=True,
        )

        thread.start()

        return job

    def _run(
        self,
        job: Job,
        *,
        model: str,
        context_tokens: int,
        confirmed_steps: set[int] | None,
    ) -> None:

        try:
            runtime = AgentRuntime(
                self.root,
                orchestrator=self.build_orchestrator(
                    model=model,
                    context_tokens=context_tokens,
                    listener=job.broadcast,
                ),
            )

            runtime.start()

            try:
                result = runtime.run(
                    job.objective,
                    confirmed_steps=confirmed_steps,
                )

            finally:
                runtime.stop()

            job.result = result.model_dump(
                mode="json"
            )

            job.status = (
                "completed"
                if result.success
                else "failed"
            )

        except Exception as exc:
            # The worker thread owns the only reference to this
            # failure. Recording it on the job is what lets the
            # UI show a cause instead of hanging.
            job.status = "error"

            job.error = (
                f"{type(exc).__name__}: {exc}"
            )

            traceback.print_exc()

        finally:
            job.broadcast.close()

    # --------------------------------------------------
    # Lookup
    # --------------------------------------------------

    def get(
        self,
        job_id: str,
    ) -> Job | None:

        with self._lock:
            return self._jobs.get(job_id)

    def recent(
        self,
        limit: int = 20,
    ) -> list[dict[str, Any]]:

        with self._lock:
            jobs = list(
                self._jobs.values()
            )

        jobs.sort(
            key=lambda job: job.created_at,
            reverse=True,
        )

        return [
            job.summary()
            for job in jobs[:limit]
        ]
