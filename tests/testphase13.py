from __future__ import annotations

import shutil
from pathlib import Path

from session.report import SessionReport
from session.session import SessionEngine

# Reuse the deterministic harness from Phase 12.
from tests.testphase12 import build_orchestrator


# ============================================================
# Helpers
# ============================================================

SANDBOX = "sandbox_phase13"

# Phase 13 drives the Phase 12 orchestrator, so it creates both
# sandboxes and is responsible for removing both. Tearing down
# only its own would leave sandbox_phase12 behind and break the
# next phase that expects a clean workspace.
SANDBOXES = (
    "sandbox_phase12",
    SANDBOX,
)


def clean(root: Path) -> None:

    for sandbox in SANDBOXES:

        path = root / sandbox

        if path.exists():
            shutil.rmtree(path)

        path.mkdir()


def remove(root: Path) -> None:

    for sandbox in SANDBOXES:

        path = root / sandbox

        if path.exists():
            shutil.rmtree(path)


def build_engine(root: Path) -> SessionEngine:

    orchestrator = build_orchestrator(root)

    return SessionEngine(
        root,
        orchestrator=orchestrator,
    )


# ============================================================
# TEST 1 — Session creation
# ============================================================


def test_session_creation(
    root: Path,
) -> SessionEngine:

    print("\n[1] Testing session creation...")

    clean(root)

    # Remove only the session store. Wiping all of .doom would
    # also destroy knowledge.db and memory.db, which phases 5-7
    # build and nothing afterwards repopulates, leaving the
    # planner with no context to assemble.
    session_dir = (
        root
        / ".doom"
        / "session"
    )

    if session_dir.exists():
        shutil.rmtree(session_dir)

    engine = build_engine(root)

    session_dir = (
        root
        / ".doom"
        / "session"
    )

    current = (
        session_dir
        / "current.json"
    )

    history = (
        session_dir
        / "history"
    )

    assert engine.session_id
    assert current.exists()
    assert history.exists()

    archives = sorted(
        history.glob("*.json")
    )

    assert len(archives) == 1

    print("✓ Session created")
    print("✓ current.json created")
    print("✓ History initialized")

    return engine


# ============================================================
# TEST 2 — Persistence
# ============================================================


def test_persistence(
    root: Path,
    engine: SessionEngine,
) -> None:

    print(
        "\n[2] Testing persistence..."
    )

    session_id = engine.session_id

    engine.save()

    reloaded = build_engine(root)

    assert (
        reloaded.session_id
        == session_id
    )

    assert (
        reloaded.total_runs
        == 0
    )

    assert (
        reloaded.successful_runs
        == 0
    )

    assert (
        reloaded.failed_runs
        == 0
    )

    print("✓ Session persisted")
    print("✓ Session reloaded")


# ============================================================
# TEST 3 — Run recording
# ============================================================


def test_run_recording(
    root: Path,
    engine: SessionEngine,
) -> None:

    print(
        "\n[3] Testing run recording..."
    )

    clean(root)

    result = engine.run(
        (
            "Create a calculator "
            "and add numeric "
            "input validation."
        )
    )

    print("\nRun success :", result.success)
    print("Run status  :", result.status)

    if result.failure:
        print(
            "Failure kind   :",
            result.failure.kind,
        )
        print(
            "Failure message:",
            result.failure.message,
        )

    if result.validation:
        print(
            "Validation:",
            result.validation.status,
        )

    assert result.success

    assert (
        engine.total_runs
        == 1
    )

    assert (
        engine.successful_runs
        == 1
    )

    assert (
        engine.failed_runs
        == 0
    )

    assert (
        len(engine.completed_objectives)
        == 1
    )

    assert (
        result.objective
        in engine.completed_objectives
    )

    assert (
        "sandbox_phase12/calculator.py"
        in engine.modified_files
    )

    assert (
        len(engine.session.runs)
        == 1
    )

    print("✓ Run recorded")
    print("✓ Memory updated")
    print("✓ Modified files tracked")
  # ============================================================
# TEST 4 — TODOs and decisions
# ============================================================


def test_memory_operations(
    root: Path,
    engine: SessionEngine,
) -> None:

    print(
        "\n[4] Testing engineering memory..."
    )

    engine.add_todo(
        "Write Phase 14."
    )

    engine.add_todo(
        "Review architecture."
    )

    assert (
        len(
            engine.outstanding_todos
        )
        == 2
    )

    first = (
        engine.outstanding_todos[0]
    )

    completed = (
        engine.memory.complete_todo(
            first.id
        )
    )

    assert completed

    engine.save()

    assert (
        len(
            engine.completed_todos
        )
        == 1
    )

    assert (
        len(
            engine.outstanding_todos
        )
        == 1
    )

    engine.add_decision(
        "Session Engine",
        (
            "Persist engineering "
            "memory after every "
            "completed run."
        ),
    )

    assert (
        len(
            engine.session.memory.decisions
        )
        == 1
    )

    decision = (
        engine.session.memory
        .decisions[0]
    )

    assert (
        decision.title
        == "Session Engine"
    )

    print("✓ TODO created")
    print("✓ TODO completed")
    print("✓ Decision stored")


# ============================================================
# TEST 5 — Reload
# ============================================================


def test_reload(
    root: Path,
    engine: SessionEngine,
) -> None:

    print(
        "\n[5] Testing reload..."
    )

    session_id = (
        engine.session_id
    )

    total_runs = (
        engine.total_runs
    )

    successful = (
        engine.successful_runs
    )

    completed = len(
        engine.completed_todos
    )

    outstanding = len(
        engine.outstanding_todos
    )

    engine.reload()

    assert (
        engine.session_id
        == session_id
    )

    assert (
        engine.total_runs
        == total_runs
    )

    assert (
        engine.successful_runs
        == successful
    )

    assert (
        len(
            engine.completed_todos
        )
        == completed
    )

    assert (
        len(
            engine.outstanding_todos
        )
        == outstanding
    )

    assert (
        len(
            engine.session.memory.decisions
        )
        == 1
    )

    print("✓ Session restored")
    print("✓ Memory restored")
    print("✓ Decisions restored")    # ============================================================
# TEST 6 — Summary
# ============================================================


def test_summary(
    engine: SessionEngine,
) -> None:

    print(
        "\n[6] Testing session summary..."
    )

    summary = engine.summary()

    assert (
        summary.session_id
        == engine.session_id
    )

    assert (
        summary.status
        == engine.status
    )

    assert (
        summary.total_runs
        == engine.total_runs
    )

    assert (
        summary.successful_runs
        == engine.successful_runs
    )

    assert (
        summary.failed_runs
        == engine.failed_runs
    )

    print("✓ Session summary generated")


# ============================================================
# TEST 7 — Report
# ============================================================


def test_report(
    engine: SessionEngine,
) -> None:

    print(
        "\n[7] Testing session report..."
    )

    report = SessionReport(
        engine.session
    )

    text = report.text()

    assert (
        "DOOM Session Report"
        in text
    )

    assert (
        engine.session_id
        in text
    )

    assert (
        "Execution"
        in text
    )

    assert (
        "Completed Objectives"
        in text
    )

    assert (
        "Modified Files"
        in text
    )

    assert (
        "Outstanding TODOs"
        in text
    )

    assert (
        "Completed TODOs"
        in text
    )

    assert (
        "Engineering Decisions"
        in text
    )

    print("✓ Human-readable report generated")


# ============================================================
# MAIN
# ============================================================


def main() -> None:

    root = Path.cwd()

    print("=" * 60)
    print("DOOM Phase 13 — Session Engine Test")
    print("=" * 60)

    try:

        engine = test_session_creation(
            root
        )

        test_persistence(
            root,
            engine,
        )

        test_run_recording(
            root,
            engine,
        )

        test_memory_operations(
            root,
            engine,
        )

        test_reload(
            root,
            engine,
        )

        test_summary(
            engine,
        )

        test_report(
            engine,
        )

        print("\n" + "=" * 60)
        print("✓ PHASE 13 PASSED")
        print("=" * 60)

    finally:

        remove(root)


if __name__ == "__main__":
    main()                                                                                     