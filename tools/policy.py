from __future__ import annotations

from pathlib import Path


class ToolPolicyError(PermissionError):
    """Raised when a requested tool operation violates policy."""


class ToolPolicy:
    """Workspace containment and filesystem protection policy."""

    PROTECTED_PARTS = frozenset(
        {
            ".git",
            ".doom",
            ".venv",
            "__pycache__",
        }
    )

    DEFAULT_MAX_READ_BYTES = 2 * 1024 * 1024
    DEFAULT_MAX_WRITE_BYTES = 2 * 1024 * 1024

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        max_read_bytes: int = DEFAULT_MAX_READ_BYTES,
        max_write_bytes: int = DEFAULT_MAX_WRITE_BYTES,
    ) -> None:
        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        if not self.root.is_dir():
            raise NotADirectoryError(
                f"Workspace does not exist: {self.root}"
            )

        if max_read_bytes <= 0:
            raise ValueError(
                "max_read_bytes must be greater than zero."
            )

        if max_write_bytes <= 0:
            raise ValueError(
                "max_write_bytes must be greater than zero."
            )

        self.max_read_bytes = max_read_bytes
        self.max_write_bytes = max_write_bytes

    def resolve(
        self,
        target: Path | str,
        *,
        allow_missing: bool = False,
    ) -> Path:
        """Resolve and validate a workspace-relative path."""

        raw = Path(target)

        if raw.is_absolute():
            raise ToolPolicyError(
                f"Absolute paths are forbidden: {target}"
            )

        if any(
            part in self.PROTECTED_PARTS
            for part in raw.parts
        ):
            raise ToolPolicyError(
                f"Protected path denied: {target}"
            )

        resolved = (
            self.root
            / raw
        ).resolve()

        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise ToolPolicyError(
                f"Path escapes workspace: {target}"
            ) from exc

        if not allow_missing and not resolved.exists():
            raise FileNotFoundError(
                f"Target does not exist: {target}"
            )

        return resolved

    def relative(
        self,
        path: Path,
    ) -> str:
        return path.relative_to(
            self.root
        ).as_posix()

    def validate_read_size(
        self,
        path: Path,
    ) -> None:
        size = path.stat().st_size

        if size > self.max_read_bytes:
            raise ToolPolicyError(
                f"Read limit exceeded: "
                f"{size:,} > "
                f"{self.max_read_bytes:,} bytes"
            )

    def validate_write_size(
        self,
        content: str,
    ) -> None:
        size = len(
            content.encode("utf-8")
        )

        if size > self.max_write_bytes:
            raise ToolPolicyError(
                f"Write limit exceeded: "
                f"{size:,} > "
                f"{self.max_write_bytes:,} bytes"
            )