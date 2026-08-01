from __future__ import annotations

from pathlib import Path

from repository.models import FileKind


class RepositoryDetector:
    """Detects languages, file roles, manifests, and probable entry points."""

    LANGUAGE_BY_EXTENSION = {
        ".py": "Python",
        ".js": "JavaScript",
        ".jsx": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TypeScript",
        ".java": "Java",
        ".kt": "Kotlin",
        ".kts": "Kotlin",
        ".go": "Go",
        ".rs": "Rust",
        ".c": "C",
        ".h": "C",
        ".cpp": "C++",
        ".cc": "C++",
        ".cxx": "C++",
        ".hpp": "C++",
        ".cs": "C#",
        ".swift": "Swift",
        ".rb": "Ruby",
        ".php": "PHP",
        ".sh": "Shell",
        ".bash": "Shell",
        ".zsh": "Shell",
        ".html": "HTML",
        ".css": "CSS",
        ".scss": "SCSS",
        ".sql": "SQL",
        ".dart": "Dart",
        ".vue": "Vue",
        ".svelte": "Svelte",
    }

    DEPENDENCY_FILES = frozenset(
        {
            "requirements.txt",
            "pyproject.toml",
            "poetry.lock",
            "uv.lock",
            "Pipfile",
            "Pipfile.lock",
            "package.json",
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
            "Cargo.toml",
            "Cargo.lock",
            "go.mod",
            "go.sum",
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "Gemfile",
            "Gemfile.lock",
        }
    )

    CONFIG_FILES = frozenset(
        {
            "pyproject.toml",
            "setup.cfg",
            "tox.ini",
            ".editorconfig",
            ".env.example",
            "Dockerfile",
            "docker-compose.yml",
            "docker-compose.yaml",
            "tsconfig.json",
            "vite.config.js",
            "vite.config.ts",
            "next.config.js",
            "next.config.mjs",
        }
    )

    ENTRY_POINT_NAMES = frozenset(
        {
            "main.py",
            "app.py",
            "server.py",
            "manage.py",
            "index.js",
            "index.ts",
            "main.js",
            "main.ts",
            "main.go",
            "main.rs",
        }
    )

    DOCUMENTATION_FILES = frozenset(
        {
            "README",
            "README.md",
            "README.rst",
            "CONTRIBUTING.md",
            "CHANGELOG.md",
            "LICENSE",
        }
    )

    @classmethod
    def detect_language(cls, path: Path) -> str | None:
        """Return the probable programming language for a file."""

        return cls.LANGUAGE_BY_EXTENSION.get(path.suffix.lower())

    @classmethod
    def detect_kind(cls, path: Path) -> FileKind:
        """Classify the high-level purpose of a file."""

        name = path.name
        lowered = name.lower()
        parts = {part.lower() for part in path.parts}

        if (
            lowered.startswith("test_")
            or lowered.endswith("_test.py")
            or lowered.endswith(".test.js")
            or lowered.endswith(".test.ts")
            or lowered.endswith(".spec.js")
            or lowered.endswith(".spec.ts")
            or "tests" in parts
            or "__tests__" in parts
        ):
            return FileKind.TEST

        if name in cls.DOCUMENTATION_FILES or path.suffix.lower() in {
            ".md",
            ".rst",
        }:
            return FileKind.DOCUMENTATION

        if cls.is_config_file(path):
            return FileKind.CONFIG

        if path.suffix.lower() in {
            ".json",
            ".csv",
            ".yaml",
            ".yml",
            ".xml",
        }:
            return FileKind.DATA

        if cls.detect_language(path) is not None:
            return FileKind.SOURCE

        return FileKind.OTHER

    @classmethod
    def is_dependency_file(cls, path: Path) -> bool:
        """Return whether the file describes project dependencies."""

        return path.name in cls.DEPENDENCY_FILES

    @classmethod
    def is_config_file(cls, path: Path) -> bool:
        """Return whether the file is a recognised configuration file."""

        return path.name in cls.CONFIG_FILES

    @classmethod
    def is_entry_point(cls, path: Path) -> bool:
        """Return whether the file is a probable application entry point."""

        return path.name in cls.ENTRY_POINT_NAMES