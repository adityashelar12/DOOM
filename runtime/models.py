from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict

from orchestrator.models import RunResult
from session.models import SessionResult


class RuntimeStatus(str, Enum):
    """
    High-level lifecycle state of the agent runtime.
    """

    IDLE = "idle"
    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    STOPPED = "stopped"


class RuntimeContext(BaseModel):
    """
    Mutable runtime state.

    This object exists only while the runtime is alive.
    It is never persisted directly.
    """

    model_config = ConfigDict(extra="forbid")

    status: RuntimeStatus = RuntimeStatus.IDLE

    session: SessionResult | None = None

    last_run: RunResult | None = None

    current_objective: str | None = None