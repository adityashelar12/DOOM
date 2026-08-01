from __future__ import annotations

from pathlib import Path


class RepositoryFilter:
    """Determines which repository paths DOOM should ignore."""

    DEFAULT_IGNORED_DIRECTORIES = frozenset(
        {
            ".git",
            ".doom",
            ".venv",
            "venv",
            "__pycache__",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
            ".idea",
            ".vscode",
            "node_modules",
            "dist",
            "build",
            "coverage",
            ".next",
            ".nuxt",
            "target",
        }
    )

    DEFAULT_IGNORED_FILES = frozenset(
        {
            ".DS_Store",
            "Thumbs.db",
        }
    )

    BINARY_EXTENSIONS = frozenset(
        {
            ".png",
            ".jpg",
            ".jpeg",
            ".gif",
            ".webp",
            ".ico",
            ".pdf",
            ".zip",
            ".tar",
            ".gz",
            ".7z",
            ".dmg",
            ".exe",
            ".dll",
            ".so",
            ".dylib",
            ".pyc",
            ".class",
            ".o",
            ".a",
            ".woff",
            ".woff2",
            ".ttf",
        }
    )

    def __init__(
        self,
        *,
        ignored_directories: set[str] | None = None,
        ignored_files: set[str] | None = None,
        max_file_size_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        if max_file_size_bytes <= 0:
            raise ValueError("max_file_size_bytes must be greater than zero.")

        self.ignored_directories = (
            self.DEFAULT_IGNORED_DIRECTORIES
            | frozenset(ignored_directories or ())
        )

        self.ignored_files = (
            self.DEFAULT_IGNORED_FILES
            | frozenset(ignored_files or ())
        )

        self.max_file_size_bytes = max_file_size_bytes

    def should_ignore_directory(self, path: Path) -> bool:
        """Return True when a directory should not be traversed."""

        return path.name in self.ignored_directories

    def should_ignore_file(self, path: Path) -> bool:
        """Return True when a file should not be scanned."""

        if path.name in self.ignored_files:
            return True

        if path.suffix.lower() in self.BINARY_EXTENSIONS:
            return True

        try:
            if path.stat().st_size > self.max_file_size_bytes:
                return True
        except OSError:
            return True

        return False