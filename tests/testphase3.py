from pathlib import Path

from repository.scanner import RepositoryScanner


def main() -> None:
    project_root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 3 — Repository Scanner Test")
    print("=" * 50)

    scanner = RepositoryScanner(project_root)
    snapshot = scanner.scan()

    print(f"\nRepository: {snapshot.root}")
    print(f"Files: {snapshot.stats.total_files}")
    print(f"Directories: {len(snapshot.directories)}")
    print(f"Size: {snapshot.stats.total_size_bytes:,} bytes")

    print("\nLanguages:")
    for language, count in snapshot.stats.languages.items():
        print(f"  {language}: {count}")

    print("\nFile kinds:")
    for kind, count in snapshot.stats.file_kinds.items():
        print(f"  {kind}: {count}")

    print("\nEntry points:")
    for path in snapshot.entry_points:
        print(f"  {path}")

    print("\nDependency files:")
    for path in snapshot.dependency_files:
        print(f"  {path}")

    print("\nConfig files:")
    for path in snapshot.config_files:
        print(f"  {path}")

    print("\nTest files:")
    for path in snapshot.test_files:
        print(f"  {path}")

    # Critical scanner guarantees
    scanned_paths = {
        str(file.relative_path)
        for file in snapshot.files
    }

    assert not any(".venv/" in path for path in scanned_paths)
    assert not any(".doom/" in path for path in scanned_paths)
    assert not any(".git/" in path for path in scanned_paths)

    assert snapshot.stats.total_files > 0
    assert "Python" in snapshot.stats.languages
    assert Path("requirements.txt") in snapshot.dependency_files

    print("\n✓ Ignore rules working")
    print("✓ Language detection working")
    print("✓ Dependency detection working")
    print("✓ Repository snapshot created")
    print("\n✓ PHASE 3 PASSED")


if __name__ == "__main__":
    main()