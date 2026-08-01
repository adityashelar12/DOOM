from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RunEventKind(str, Enum):
    RUN_STARTED = "run_started"
    STAGE_CHANGED = "stage_changed"
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    RUN_FINISHED = "run_finished"


class RunEvent(BaseModel):
    """
    One observable moment in a run.

    A transport record, not a domain object. `status` is a
    plain string rather than RunStatus so that this package
    depends on nothing else in DOOM: the orchestrator, the
    executor, the server and later the agent workers all
    import events, and none of them should be forced through
    a shared enum to do so.

    Serializable by design. The same record streams to a UI
    today and crosses a process boundary when specialist
    agents become separate workers.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    run_id: str

    sequence: int = Field(ge=0)

    timestamp: datetime

    kind: RunEventKind

    status: str | None = None

    message: str = ""

    payload: dict[str, Any] = Field(
        default_factory=dict
    )
