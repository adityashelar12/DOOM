from __future__ import annotations

from pathlib import Path


class ImportResolver:
    """
    Resolves Python import paths to files inside the repository.

    Example:
        repository.scanner
            ↓
        repository/scanner.py
    """

    def __init__(
        self,
        repository_root: Path | str,
    ) -> None:
        self.root = (
            Path(repository_root)
            .expanduser()
            .resolve()
        )

    def resolve(
        self,
        import_name: str,
        source_file: Path | str | None = None,
    ) -> Path | None:
        """
        Resolve an import to a repository-relative Python file.

        External packages return None.
        """

        if not import_name:
            return None

        if import_name.startswith("."):
            return self._resolve_relative(
                import_name,
                source_file,
            )

        return self._resolve_absolute(import_name)

    def _resolve_absolute(
        self,
        import_name: str,
    ) -> Path | None:
        """Resolve an absolute Python import."""

        parts = import_name.split(".")

        module_candidate = (
            self.root.joinpath(*parts).with_suffix(".py")
        )

        if module_candidate.is_file():
            return module_candidate.relative_to(self.root)

        package_candidate = (
            self.root.joinpath(*parts) / "__init__.py"
        )

        if package_candidate.is_file():
            return package_candidate.relative_to(self.root)

        return None

    def _resolve_relative(
        self,
        import_name: str,
        source_file: Path | str | None,
    ) -> Path | None:
        """Resolve a relative Python import."""

        if source_file is None:
            return None

        source_path = Path(source_file)

        if not source_path.is_absolute():
            source_path = self.root / source_path

        source_path = source_path.resolve()

        try:
            source_path.relative_to(self.root)
        except ValueError:
            return None

        level = len(import_name) - len(
            import_name.lstrip(".")
        )

        module_name = import_name[level:]

        base = source_path.parent

        for _ in range(max(level - 1, 0)):
            base = base.parent

        if module_name:
            parts = module_name.split(".")
            candidate = base.joinpath(*parts)
        else:
            candidate = base

        module_candidate = candidate.with_suffix(".py")

        if module_candidate.is_file():
            return module_candidate.relative_to(self.root)

        package_candidate = candidate / "__init__.py"

        if package_candidate.is_file():
            return package_candidate.relative_to(self.root)

        return None