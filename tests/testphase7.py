from pathlib import Path

from context.assembler import ContextAssembler
from context.budget import ContextBudget
from context.formatter import ContextFormatter
from context.models import ContextItemType
from context.selector import ContextSelector
from memory.manager import MemoryManager
from memory.models import MemoryType


def main() -> None:
    root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 7 — Context Engine Test")
    print("=" * 50)

    # --------------------------------------------------
    # TEST 1 — Ensure useful project memory exists
    # --------------------------------------------------

    print("\n[1] Preparing project context...")

    manager = MemoryManager(root)

    memory = manager.remember(
        (
            "RepositoryIndexer coordinates repository scanning, "
            "hashing, reading, symbol extraction and persistence."
        ),
        memory_type=MemoryType.ARCHITECTURE,
        importance=9,
        tags=(
            "RepositoryIndexer",
            "repository",
            "indexing",
        ),
        source="phase7-test",
    )

    print(f"Memory created: {memory.id}")
    print("✓ Project context prepared")

    # --------------------------------------------------
    # TEST 2 — Context selection
    # --------------------------------------------------

    print("\n[2] Selecting relevant context...")

    selector = ContextSelector(root)

    task = (
        "Understand RepositoryIndexer and its "
        "repository dependencies"
    )

    candidates = selector.select(task)

    assert candidates

    print(f"Candidates: {len(candidates)}")

    types = {
        item.type
        for item in candidates
    }

    assert ContextItemType.MEMORY in types
    assert ContextItemType.SYMBOL in types
    assert ContextItemType.SOURCE in types

    print("✓ Memory selected")
    print("✓ Symbols selected")
    print("✓ Source selected")

    # --------------------------------------------------
    # TEST 3 — RepositoryIndexer discovery
    # --------------------------------------------------

    print("\n[3] Checking symbol discovery...")

    symbol_items = [
        item
        for item in candidates
        if item.type == ContextItemType.SYMBOL
    ]

    assert any(
        "RepositoryIndexer" in item.content
        for item in symbol_items
    )

    print("✓ RepositoryIndexer discovered")

    # --------------------------------------------------
    # TEST 4 — Knowledge graph source expansion
    # --------------------------------------------------

    print("\n[4] Checking dependency expansion...")

    source_items = [
        item
        for item in candidates
        if item.type == ContextItemType.SOURCE
    ]

    source_paths = {
        item.source
        for item in source_items
    }

    print("Selected source files:")

    for source in sorted(
        path
        for path in source_paths
        if path is not None
    ):
        print(f"  → {source}")

    assert "repository/indexer.py" in source_paths

    assert (
        "repository/scanner.py" in source_paths
        or "repository/database.py" in source_paths
    )

    print("✓ Knowledge graph expanded relevant files")

    # --------------------------------------------------
    # TEST 5 — Budget enforcement
    # --------------------------------------------------

    print("\n[5] Testing context budget...")

    assembler = ContextAssembler(
        root,
        max_tokens=4000,
    )

    package = assembler.assemble(task)

    assert package.estimated_tokens <= 4000
    assert package.budget_tokens == 4000

    print(
        f"Context usage: "
        f"{package.estimated_tokens}/"
        f"{package.budget_tokens}"
    )

    print(f"Items selected: {len(package.items)}")
    print(f"Truncated: {package.truncated}")

    print("✓ Context budget enforced")

    # --------------------------------------------------
    # TEST 6 — Tiny budget / truncation
    # --------------------------------------------------

    print("\n[6] Testing aggressive budget control...")

    tiny_assembler = ContextAssembler(
        root,
        max_tokens=200,
    )

    tiny_package = tiny_assembler.assemble(task)

    assert tiny_package.estimated_tokens <= 200
    assert tiny_package.truncated

    print(
        f"Tiny context: "
        f"{tiny_package.estimated_tokens}/200"
    )

    print("✓ Oversized context rejected")

    # --------------------------------------------------
    # TEST 7 — LLM formatting
    # --------------------------------------------------

    print("\n[7] Formatting context for LLM...")

    formatted = ContextFormatter.format(
        package
    )

    assert "# DOOM TASK" in formatted
    assert task in formatted
    assert "# CONTEXT METADATA" in formatted

    if any(
        item.type == ContextItemType.MEMORY
        for item in package.items
    ):
        assert "# RELEVANT MEMORY" in formatted

    if any(
        item.type == ContextItemType.SOURCE
        for item in package.items
    ):
        assert "# SOURCE CODE" in formatted

    print(f"Formatted characters: {len(formatted):,}")
    print("✓ LLM-ready context generated")

    # --------------------------------------------------
    # TEST 8 — No duplicate context sources
    # --------------------------------------------------

    print("\n[8] Checking context deduplication...")

    keys = [
        (
            item.type,
            item.source,
        )
        for item in candidates
    ]

    assert len(keys) == len(set(keys))

    print("✓ Duplicate context removed")

    # --------------------------------------------------
    # TEST 9 — Empty task protection
    # --------------------------------------------------

    print("\n[9] Checking invalid task protection...")

    try:
        assembler.assemble("   ")

    except ValueError:
        print("✓ Empty task rejected")

    else:
        raise AssertionError(
            "Empty task should have raised ValueError."
        )

    print("\n" + "=" * 50)
    print("✓ PHASE 7 PASSED")
    print("=" * 50)


if __name__ == "__main__":
    main()