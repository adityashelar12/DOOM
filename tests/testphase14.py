from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from orchestrator.models import (
    RunResult,
    RunStatus,
)

from runtime.models import RuntimeStatus
from runtime.runtime import AgentRuntime
from runtime.state import (
    InvalidRuntimeTransition,
    RuntimeStateMachine,
)

from session.session import SessionEngine


# ============================================================
# Fake orchestrator
# ============================================================

class FakeOrchestrator:

    def run(
        self,
        objective: str,
        *,
        confirmed_steps=None,
        validation_commands=None,
    ) -> RunResult:

        return RunResult(
            run_id=str(uuid4()),
            objective=objective,
            status=RunStatus.COMPLETED,
            success=True,
        )


# ============================================================
# Helpers
# ============================================================

def build_runtime(
    root: Path,
) -> AgentRuntime:

    session = SessionEngine(
        root,
        orchestrator=FakeOrchestrator(),
    )

    runtime = AgentRuntime.__new__(
        AgentRuntime
    )

    runtime.workspace = root
    runtime._state = RuntimeStateMachine()
    runtime.session = session

    return runtime


# ============================================================
# TEST 1
# ============================================================

def test_state_machine():

    print(
        "\n[1] Runtime state machine..."
    )

    state = RuntimeStateMachine()

    assert (
        state.status
        == RuntimeStatus.IDLE
    )

    state.transition(
        RuntimeStatus.INITIALIZING
    )

    state.transition(
        RuntimeStatus.READY
    )

    state.transition(
        RuntimeStatus.RUNNING
    )

    state.transition(
        RuntimeStatus.READY
    )

    state.transition(
        RuntimeStatus.STOPPED
    )

    assert (
        state.status
        == RuntimeStatus.STOPPED
    )

    print("✓ Lifecycle accepted")

    bad = RuntimeStateMachine()

    try:

        bad.transition(
            RuntimeStatus.RUNNING
        )

    except InvalidRuntimeTransition:
        pass

    else:
        raise AssertionError(
            "Illegal transition accepted."
        )

    print("✓ Invalid transition rejected")
