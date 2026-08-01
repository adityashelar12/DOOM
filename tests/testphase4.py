from pathlib import Path

from repository.database import RepositoryDatabase
from repository.indexer import RepositoryIndexer


def main() -> None:
    root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 4 — Repository Index Test")
    print("=" * 50)

    indexer = RepositoryIndexer(root)


    # TEST 1 — First / current indexing run

    print("\n[1] Running repository index...")

    first = indexer.index()

    print(f"Scanned : {first.scanned}")
    print(f"Indexed : {first.indexed}")
    print(f"Skipped : {first.skipped}")
    print(f"Removed : {first.removed}")
    print(f"Failed  : {first.failed}")

    assert first.scanned > 0
    assert first.failed == 0


    # TEST 2 — Incremental indexing


    print("\n[2] Running index again without changes...")

    second = indexer.index()

    print(f"Scanned : {second.scanned}")
    print(f"Indexed : {second.indexed}")
    print(f"Skipped : {second.skipped}")
    print(f"Removed : {second.removed}")
    print(f"Failed  : {second.failed}")

    assert second.scanned == first.scanned
    assert second.indexed == 0
    assert second.skipped == second.scanned
    assert second.failed == 0


    # TEST 3 — Database persistence


    print("\n[3] Checking persistent SQLite index...")

    database_path = root / ".doom" / "index.db"

    assert database_path.exists()
    assert database_path.is_file()

    print(f"Database: {database_path}")
    print("✓ SQLite index exists")


    # TEST 4 — Indexed files


    print("\n[4] Checking indexed files...")

    database = RepositoryDatabase(root)
    indexed_files = database.list_indexed_files()

    assert len(indexed_files) > 0

    print(f"Indexed files stored: {len(indexed_files)}")
    print("✓ File metadata persisted")


    # TEST 5 — Python symbol extraction


    print("\n[5] Searching for RepositoryScanner symbol...")

    results = database.search_symbols(
        "RepositoryScanner"
    )

    assert results

    for result in results:
        print(
            f"{result['kind']} "
            f"{result['name']} "
            f"→ {result['path']}:"
            f"{result['line_start']}"
        )

    print("✓ Python symbols searchable")


    # TEST 6 — DOOM must not index itself


    print("\n[6] Checking exclusions...")

    assert not any(
        path.startswith(".doom/")
        for path in indexed_files
    )

    assert not any(
        path.startswith(".venv/")
        for path in indexed_files
    )

    assert not any(
        path.startswith(".git/")
        for path in indexed_files
    )

    print("✓ .doom excluded")
    print("✓ .venv excluded")
    print("✓ .git excluded")

    print("\n" + "=" * 50)
    print("✓ PHASE 4 PASSED")
    print("=" * 50)


if __name__ == "__main__":
    main()