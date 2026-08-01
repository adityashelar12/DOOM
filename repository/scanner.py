from __future__ import annotations

import os
from pathlib import Path

from repository.detector import RepositoryDetector
from repository.filters import RepositoryFilter
from repository.models import (
    RepositoryFile,
    RepositorySnapshot,
    RepositoryStats,
)


class RepositoryScanner:
    """Scans a repository and produces a deterministic metadata snapshot."""

    def __init__(
        self,
        repository_root: Path | str,
        repository_filter: RepositoryFilter | None = None,
    ) -> None:
        self.root = Path(repository_root).expanduser().resolve()

        if not self.root.exists():
            raise FileNotFoundError(
                f"Repository does not exist: {self.root}"
            )

        if not self.root.is_dir():
            raise NotADirectoryError(
                f"Repository root is not a directory: {self.root}"
            )

        self.filter = repository_filter or RepositoryFilter()
        self.detector = RepositoryDetector()

    def scan(self) -> RepositorySnapshot:
        """Scan the repository and return its metadata snapshot."""

        files: list[RepositoryFile] = []
        directories: list[Path] = []

        entry_points: list[Path] = []
        dependency_files: list[Path] = []
        config_files: list[Path] = []
        test_files: list[Path] = []

        for current_root, directory_names, file_names in os.walk(
            self.root,
            topdown=True,
            followlinks=False,
        ):
            current_path = Path(current_root)

            directory_names[:] = sorted(
                directory
                for directory in directory_names
                if not self.filter.should_ignore_directory(
                    current_path / directory
                )
            )

            for directory in directory_names:
                directories.append(
                    (current_path / directory).relative_to(self.root)
                )

            for file_name in sorted(file_names):
                path = current_path / file_name

                if path.is_symlink():
                    continue

                if self.filter.should_ignore_file(path):
                    continue

                repository_file = self._build_file(path)
                files.append(repository_file)

                relative_path = repository_file.relative_path

                if repository_file.is_entry_point:
                    entry_points.append(relative_path)

                if self.detector.is_dependency_file(path):
                    dependency_files.append(relative_path)

                if self.detector.is_config_file(path):
                    config_files.append(relative_path)

                if repository_file.kind.value == "test":
                    test_files.append(relative_path)

        stats = self._build_stats(files)

        return RepositorySnapshot(
            root=self.root,
            files=files,
            directories=directories,
            entry_points=entry_points,
            dependency_files=dependency_files,
            config_files=config_files,
            test_files=test_files,
            stats=stats,
        )

    def _build_file(self, path: Path) -> RepositoryFile:
        """Build metadata for one repository file."""

        try:
            size_bytes = path.stat().st_size
        except OSError:
            size_bytes = 0

        return RepositoryFile(
            path=path,
            relative_path=path.relative_to(self.root),
            extension=path.suffix.lower(),
            size_bytes=size_bytes,
            language=self.detector.detect_language(path),
            kind=self.detector.detect_kind(path),
            is_entry_point=self.detector.is_entry_point(path),
        )

    @staticmethod
    def _build_stats(
        files: list[RepositoryFile],
    ) -> RepositoryStats:
        """Build aggregate statistics from scanned files."""

        languages: dict[str, int] = {}
        file_kinds: dict[str, int] = {}
        total_size = 0

        for file in files:
            total_size += file.size_bytes

            if file.language:
                languages[file.language] = (
                    languages.get(file.language, 0) + 1
                )

            kind = file.kind.value
            file_kinds[kind] = file_kinds.get(kind, 0) + 1

        return RepositoryStats(
            total_files=len(files),
            total_size_bytes=total_size,
            languages=languages,
            file_kinds=file_kinds,
        )