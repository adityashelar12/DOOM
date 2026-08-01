from pathlib import Path

from memory.database import MemoryDatabase
from memory.dna import ProjectDNABuilder
from memory.manager import MemoryManager
from memory.models import (
    MemoryStatus,
    MemoryType,
)
from memory.retrieval import MemoryRetriever


def main() -> None:
    root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 6 — Project Memory / DNA Test")
    print("=" * 50)

    manager = MemoryManager(root)
    database = MemoryDatabase(root)
    retriever = MemoryRetriever(root)

    # Keep this integration test repeatable.
    for memory in database.list_memories():
        database.delete(memory.id)

    # --------------------------------------------------
    # TEST 1 — Create durable memories
    # --------------------------------------------------

    print("\n[1] Creating project memories...")

    goal = manager.remember(
        "Build DOOM as an efficient offline coding agent.",
        memory_type=MemoryType.GOAL,
        importance=10,
        tags=("doom", "agent", "offline"),
        source="phase6-test",
    )

    architecture = manager.remember(
        "Repository intelligence must remain deterministic before LLM reasoning.",
        memory_type=MemoryType.ARCHITECTURE,
        importance=9,
        tags=("repository", "llm", "architecture"),
        source="phase6-test",
    )

    decision = manager.remember(
        "Use SQLite for persistent local project intelligence.",
        memory_type=MemoryType.DECISION,
        importance=8,
        tags=("sqlite", "storage"),
        source="phase6-test",
    )

    lesson = manager.remember(
        "Validate Python and dependency compatibility before execution.",
        memory_type=MemoryType.LESSON,
        importance=8,
        tags=("python", "dependencies"),
        source="phase6-test",
    )

    instruction = manager.remember(
        "Sentry Mode should explain meaningful execution steps.",
        memory_type=MemoryType.USER_INSTRUCTION,
        importance=10,
        tags=("sentry", "learning"),
        source="phase6-test",
    )

    assert manager.get(goal.id) is not None
    assert manager.get(architecture.id) is not None

    print("✓ Memories created and persisted")

    # --------------------------------------------------
    # TEST 2 — Persistent database
    # --------------------------------------------------

    print("\n[2] Checking memory database...")

    database_path = root / ".doom" / "memory.db"

    assert database_path.exists()
    assert database_path.is_file()

    memories = database.list_memories()

    assert len(memories) == 5

    print(f"Database: {database_path}")
    print(f"Stored memories: {len(memories)}")
    print("✓ Persistent memory working")

    # --------------------------------------------------
    # TEST 3 — Relevant retrieval
    # --------------------------------------------------

    print("\n[3] Testing memory retrieval...")

    results = retriever.search(
        "repository LLM architecture"
    )

    assert results

    for result in results:
        print(
            f"{result.score:.1f} → "
            f"{result.memory.type.value}: "
            f"{result.memory.content}"
        )

    assert any(
        result.memory.id == architecture.id
        for result in results
    )

    print("✓ Relevant memory retrieval working")

    # --------------------------------------------------
    # TEST 4 — Status lifecycle
    # --------------------------------------------------

    print("\n[4] Testing memory lifecycle...")

    updated = manager.set_status(
        lesson.id,
        MemoryStatus.RESOLVED,
    )

    assert updated.status == MemoryStatus.RESOLVED

    active = database.list_memories(
        status=MemoryStatus.ACTIVE
    )

    assert all(
        memory.id != lesson.id
        for memory in active
    )

    print("✓ Memory status lifecycle working")

    # --------------------------------------------------
    # TEST 5 — Project DNA
    # --------------------------------------------------

    print("\n[5] Building Project DNA...")

    dna = ProjectDNABuilder(root).build(
        project_name="DOOM",
        description=(
            "Local persistent coding-agent architecture."
        ),
    )

    assert any(
        "offline coding agent" in item
        for item in dna.goals
    )

    assert any(
        "deterministic" in item
        for item in dna.architecture
    )

    assert any(
        "SQLite" in item
        for item in dna.decisions
    )

    assert any(
        "Sentry Mode" in item
        for item in dna.instructions
    )

    # Resolved lesson should not enter active DNA.
    assert not any(
        "dependency compatibility" in item
        for item in dna.lessons
    )

    print(f"Project: {dna.name}")
    print(f"Goals: {len(dna.goals)}")
    print(f"Architecture rules: {len(dna.architecture)}")
    print(f"Decisions: {len(dna.decisions)}")
    print(f"Instructions: {len(dna.instructions)}")

    print("✓ Project DNA generated")

    # --------------------------------------------------
    # TEST 6 — Forget memory
    # --------------------------------------------------

    print("\n[6] Testing explicit forgetting...")

    manager.forget(decision.id)

    assert manager.get(decision.id) is None

    print("✓ Memory deletion working")

    # --------------------------------------------------
    # TEST 7 — Persistence across new instances
    # --------------------------------------------------

    print("\n[7] Testing persistence across instances...")

    fresh_database = MemoryDatabase(root)

    persisted = fresh_database.get(goal.id)

    assert persisted is not None
    assert persisted.content == goal.content

    print("✓ Memory survives manager/database restart")

    print("\n" + "=" * 50)
    print("✓ PHASE 6 PASSED")
    print("=" * 50)


if __name__ == "__main__":
    main()