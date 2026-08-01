from __future__ import annotations

import shutil
from pathlib import Path

from events.bus import (
    NullListener,
    RecordingListener,
    RunEventEmitter,
)
from events.models import RunEvent, RunEventKind

from executor.executor import Executor
from orchestrator.orchestrator import Orchestrator
from validator.recovery import RecoveryEngine
from validator.validator import ValidationEngine

from tests.testphase12 import (
    FakeExecutionLLM,
    FakePlanner,
    FakeRecoveryLLM,
)


SANDBOX = "sandbox_phase12"


# ============================================================
# Helpers
# ============================================================

def build_orchestrator(
    root: Path,
    listener=None,
) -> Orchestrator:
    """
    Same component graph as Phase 12, with an observer.

    Reusing the Phase 12 fakes keeps this test deterministic
    and means an event regression cannot be masked by a
    different execution path.
    """

    return Orchestrator(
        root,
        planner=FakePlanner(),
        executor=Executor(
            root,
            llm=FakeExecutionLLM(),
        ),
        validator=ValidationEngine(
            root
        ),
        recovery=RecoveryEngine(
            root,
            llm=FakeRecoveryLLM(),
            max_repair_attempts=3,
        ),
        listener=listener,
    )


def clean(root: Path) -> None:

    sandbox = root / SANDBOX

    if sandbox.exists():
        shutil.rmtree(sandbox)

    sandbox.mkdir()


def remove(root: Path) -> None:

    sandbox = root / SANDBOX

    if sandbox.exists():
        shutil.rmtree(sandbox)


# ============================================================
# TEST 1 — Emitter sequencing
# ============================================================

def test_emitter_sequencing() -> None:

    print("\n[1] Testing emitter sequencing...")

    recorder = RecordingListener()

    emitter = RunEventEmitter(
        "run-1",
        recorder,
    )

    for index in range(5):
        emitter.emit(
            RunEventKind.STAGE_CHANGED,
            message=f"event {index}",
        )

    assert len(recorder.events) == 5

    # Monotonic and gapless, so a client can detect a dropped
    # event rather than silently missing one.
    assert [
        event.sequence
        for event in recorder.events
    ] == [0, 1, 2, 3, 4]

    assert all(
        event.run_id == "run-1"
        for event in recorder.events
    )

    print("✓ Sequence numbers monotonic and gapless")


# ============================================================
# TEST 2 — Null listener is silent
# ============================================================

def test_null_listener() -> None:

    print("\n[2] Testing null listener...")

    emitter = RunEventEmitter(
        "run-2",
        NullListener(),
    )

    emitter.emit(
        RunEventKind.RUN_STARTED
    )

    # Sequence still advances so an unobserved run and an
    # observed one produce identical numbering.
    assert emitter.sequence == 1

    default = RunEventEmitter(
        "run-3"
    )

    default.emit(
        RunEventKind.RUN_STARTED
    )

    assert default.sequence == 1

    print("✓ Events discarded without error")
    print("✓ Default listener requires no argument")


# ============================================================
# TEST 3 — Events survive serialization
# ============================================================

def test_serialization() -> None:

    print("\n[3] Testing event serialization...")

    recorder = RecordingListener()

    RunEventEmitter(
        "run-4",
        recorder,
    ).emit(
        RunEventKind.STEP_COMPLETED,
        status="executing",
        message="patched",
        payload={
            "step_id": 1,
            "target": "calc.py",
        },
    )

    original = recorder.events[0]

    restored = RunEvent.model_validate_json(
        original.model_dump_json()
    )

    # This is the property that lets the same record cross a
    # process boundary when agents become workers.
    assert restored == original
    assert restored.payload["step_id"] == 1

    print("✓ Round trips through JSON unchanged")


# ============================================================
# TEST 4 — Observed run emits the full lifecycle
# ============================================================

def test_run_lifecycle(
    root: Path,
) -> None:

    print("\n[4] Testing observed run lifecycle...")

    clean(root)

    recorder = RecordingListener()

    result = build_orchestrator(
        root,
        recorder,
    ).run(
        "Create and verify a calculator module."
    )

    assert result.success

    kinds = recorder.kinds

    assert kinds[0] == RunEventKind.RUN_STARTED
    assert kinds[-1] == RunEventKind.RUN_FINISHED

    # Exactly one bracket per run, whichever of the ten exit
    # paths the orchestrator takes.
    assert kinds.count(
        RunEventKind.RUN_STARTED
    ) == 1

    assert kinds.count(
        RunEventKind.RUN_FINISHED
    ) == 1

    assert [
        event.sequence
        for event in recorder.events
    ] == list(
        range(len(recorder.events))
    )

    run_ids = {
        event.run_id
        for event in recorder.events
    }

    assert len(run_ids) == 1
    assert result.run_id in run_ids

    print(f"✓ {len(recorder.events)} events emitted")
    print("✓ Run bracketed exactly once")
    print("✓ All events share the run id")


# ============================================================
# TEST 5 — Stage order matches the state machine
# ============================================================

def test_stage_order(
    root: Path,
) -> None:

    print("\n[5] Testing stage progression...")

    clean(root)

    recorder = RecordingListener()

    build_orchestrator(
        root,
        recorder,
    ).run(
        "Create and verify a calculator module."
    )

    stages = [
        event.status
        for event in recorder.events
        if event.kind
        == RunEventKind.STAGE_CHANGED
    ]

    assert stages == [
        "planning",
        "planned",
        "snapshotted",
        "executing",
        "validating",
        "completed",
    ], stages

    print(f"✓ {' -> '.join(stages)}")


# ============================================================
# TEST 6 — Step events report real work
# ============================================================

def test_step_events(
    root: Path,
) -> None:

    print("\n[6] Testing step events...")

    clean(root)

    recorder = RecordingListener()

    build_orchestrator(
        root,
        recorder,
    ).run(
        "Create and verify a calculator module."
    )

    started = [
        event
        for event in recorder.events
        if event.kind
        == RunEventKind.STEP_STARTED
    ]

    completed = [
        event
        for event in recorder.events
        if event.kind
        == RunEventKind.STEP_COMPLETED
    ]

    assert started
    assert len(started) == len(completed)

    # Every started step retires exactly once, so a UI never
    # shows a step stuck in progress.
    assert [
        event.payload["step_id"]
        for event in started
    ] == [
        event.payload["step_id"]
        for event in completed
    ]

    assert any(
        event.payload.get("diff")
        for event in completed
    )

    print(
        f"✓ {len(started)} steps started, "
        f"{len(completed)} completed"
    )

    print("✓ Every started step retired once")
    print("✓ Diffs carried on step events")


# ============================================================
# TEST 7 — Observation does not change behaviour
# ============================================================

def test_observation_is_inert(
    root: Path,
) -> None:

    print("\n[7] Testing observation is inert...")

    clean(root)

    observed = build_orchestrator(
        root,
        RecordingListener(),
    ).run(
        "Create and verify a calculator module."
    )

    clean(root)

    unobserved = build_orchestrator(
        root,
        None,
    ).run(
        "Create and verify a calculator module."
    )

    assert observed.status == unobserved.status
    assert observed.success == unobserved.success

    assert (
        observed.mutation_targets
        == unobserved.mutation_targets
    )

    assert (
        [
            step.status
            for step in observed.execution.results
        ]
        == [
            step.status
            for step in unobserved.execution.results
        ]
    )

    print("✓ Observed and unobserved runs agree")


# ============================================================
# Entry point
# ============================================================

def main() -> None:

    root = Path.cwd()

    print("=" * 60)
    print("DOOM Phase 15 — Run Event Bus Test")
    print("=" * 60)

    try:
        test_emitter_sequencing()
        test_null_listener()
        test_serialization()

        test_run_lifecycle(root)
        test_stage_order(root)
        test_step_events(root)
        test_observation_is_inert(root)

        print("\n" + "=" * 60)
        print("✓ PHASE 15 PASSED")
        print("=" * 60)

    finally:
        remove(root)


if __name__ == "__main__":
    main()
