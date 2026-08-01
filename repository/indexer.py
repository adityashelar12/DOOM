from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from repository.database import RepositoryDatabase
from repository.hasher import FileHasher
from repository.reader import FileReader
from repository.scanner import RepositoryScanner
from repository.symbols import SymbolExtractor


@dataclass(frozen=True, slots=True)
class IndexResult:
    """Summary of one repository indexing operation."""

    scanned: int
    indexed: int
    skipped: int
    removed: int
    failed: int


class RepositoryIndexer:
    """Builds and incrementally updates the repository index."""

    def __init__(
        self,
        repository_root: Path | str,
    ) -> None:
        self.root = (
            Path(repository_root)
            .expanduser()
            .resolve()
        )

        self.scanner = RepositoryScanner(self.root)
        self.database = RepositoryDatabase(self.root)
        self.reader = FileReader()

    def index(self) -> IndexResult:
        """Scan the repository and update only changed files."""

        snapshot = self.scanner.scan()

        indexed = 0
        skipped = 0
        failed = 0

        current_paths: set[str] = set()

        for repository_file in snapshot.files:
            relative_path = repository_file.relative_path
            absolute_path = repository_file.path

            path_key = str(relative_path)
            current_paths.add(path_key)

            try:
                file_hash = FileHasher.hash_file(
                    absolute_path
                )

                existing_hash = (
                    self.database.get_file_hash(
                        relative_path
                    )
                )

                if existing_hash == file_hash:
                    skipped += 1
                    continue

                source = self.reader.read(
                    absolute_path
                )

                symbols = SymbolExtractor.extract(
                    source,
                    repository_file.language,
                )

                self.database.upsert_file(
                    relative_path=relative_path,
                    file_hash=file_hash,
                    language=repository_file.language,
                    kind=repository_file.kind.value,
                    size_bytes=repository_file.size_bytes,
                    indexed_at=datetime.now(
                        timezone.utc
                    ).isoformat(),
                    symbol_result=symbols,
                )

                indexed += 1

            except (
                OSError,
                UnicodeError,
                ValueError,
            ):
                failed += 1

        stored_paths = (
            self.database.list_indexed_files()
        )

        deleted_paths = stored_paths - current_paths

        for path in deleted_paths:
            self.database.remove_file(path)

        return IndexResult(
            scanned=len(snapshot.files),
            indexed=indexed,
            skipped=skipped,
            removed=len(deleted_paths),
            failed=failed,
        )