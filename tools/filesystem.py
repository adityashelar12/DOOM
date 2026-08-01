from __future__ import annotations

import os
import tempfile
from pathlib import Path

from tools.diff import DiffGenerator
from tools.models import (
    ToolOperation,
    ToolResult,
    ToolStatus,
)
from tools.policy import (
    ToolPolicy,
    ToolPolicyError,
)


class FileSystemTool:
    """Controlled filesystem operations inside one workspace."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        policy: ToolPolicy | None = None,
    ) -> None:
        self.policy = (
            policy
            if policy is not None
            else ToolPolicy(workspace_root)
        )

    def read(
        self,
        target: Path | str,
    ) -> ToolResult:

        try:
            path = self.policy.resolve(target)

            if not path.is_file():
                raise IsADirectoryError(
                    f"Not a file: {target}"
                )

            self.policy.validate_read_size(path)

            content = path.read_text(
                encoding="utf-8",
                errors="replace",
            )

            return ToolResult(
                operation=ToolOperation.READ,
                status=ToolStatus.SUCCESS,
                target=self.policy.relative(path),
                message="File read successfully.",
                content=content,
                metadata={
                    "bytes": path.stat().st_size,
                },
            )

        except ToolPolicyError as exc:
            return self._denied(
                ToolOperation.READ,
                target,
                exc,
            )

        except OSError as exc:
            return self._failed(
                ToolOperation.READ,
                target,
                exc,
            )

    def create(
        self,
        target: Path | str,
        content: str = "",
    ) -> ToolResult:

        try:
            path = self.policy.resolve(
                target,
                allow_missing=True,
            )

            if path.exists():
                return ToolResult(
                    operation=ToolOperation.CREATE,
                    status=ToolStatus.FAILED,
                    target=str(target),
                    message="Target already exists.",
                )

            self.policy.validate_write_size(
                content
            )

            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            self._atomic_write(
                path,
                content,
            )

            relative = self.policy.relative(path)

            return ToolResult(
                operation=ToolOperation.CREATE,
                status=ToolStatus.SUCCESS,
                target=relative,
                message="File created successfully.",
                content=content,
                diff=DiffGenerator.unified(
                    "",
                    content,
                    path=relative,
                ),
                metadata={
                    "bytes_written": len(
                        content.encode("utf-8")
                    ),
                },
            )

        except ToolPolicyError as exc:
            return self._denied(
                ToolOperation.CREATE,
                target,
                exc,
            )

        except OSError as exc:
            return self._failed(
                ToolOperation.CREATE,
                target,
                exc,
            )

    def write(
        self,
        target: Path | str,
        content: str,
    ) -> ToolResult:

        try:
            path = self.policy.resolve(target)

            if not path.is_file():
                raise IsADirectoryError(
                    f"Not a file: {target}"
                )

            self.policy.validate_read_size(path)
            self.policy.validate_write_size(content)

            before = path.read_text(
                encoding="utf-8",
                errors="replace",
            )

            relative = self.policy.relative(path)

            if before == content:
                return ToolResult(
                    operation=ToolOperation.WRITE,
                    status=ToolStatus.NO_CHANGE,
                    target=relative,
                    message="File already contains requested content.",
                    diff="",
                )

            self._atomic_write(
                path,
                content,
            )

            return ToolResult(
                operation=ToolOperation.WRITE,
                status=ToolStatus.SUCCESS,
                target=relative,
                message="File written successfully.",
                diff=DiffGenerator.unified(
                    before,
                    content,
                    path=relative,
                ),
                metadata={
                    "bytes_written": len(
                        content.encode("utf-8")
                    ),
                },
            )

        except ToolPolicyError as exc:
            return self._denied(
                ToolOperation.WRITE,
                target,
                exc,
            )

        except OSError as exc:
            return self._failed(
                ToolOperation.WRITE,
                target,
                exc,
            )

    def delete(
        self,
        target: Path | str,
        *,
        confirmed: bool = False,
    ) -> ToolResult:
        """
        Explicit high-risk deletion.

        Deletion is denied unless the caller has already obtained
        confirmation.
        """

        if not confirmed:
            return ToolResult(
                operation=ToolOperation.DELETE,
                status=ToolStatus.DENIED,
                target=str(target),
                message=(
                    "Deletion requires explicit confirmation."
                ),
            )

        try:
            path = self.policy.resolve(target)

            if not path.is_file():
                raise IsADirectoryError(
                    "Phase 9 deletion supports files only."
                )

            self.policy.validate_read_size(path)

            before = path.read_text(
                encoding="utf-8",
                errors="replace",
            )

            relative = self.policy.relative(path)

            path.unlink()

            return ToolResult(
                operation=ToolOperation.DELETE,
                status=ToolStatus.SUCCESS,
                target=relative,
                message="File deleted successfully.",
                diff=DiffGenerator.unified(
                    before,
                    "",
                    path=relative,
                ),
            )

        except ToolPolicyError as exc:
            return self._denied(
                ToolOperation.DELETE,
                target,
                exc,
            )

        except OSError as exc:
            return self._failed(
                ToolOperation.DELETE,
                target,
                exc,
            )

    @staticmethod
    def _atomic_write(
        path: Path,
        content: str,
    ) -> None:
        """
        Write to a temporary sibling file and atomically replace target.
        """

        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".doomtmp",
            dir=path.parent,
        )

        temporary = Path(
            temporary_name
        )

        try:
            with os.fdopen(
                fd,
                "w",
                encoding="utf-8",
                newline="",
            ) as file:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())

            os.replace(
                temporary,
                path,
            )

        except Exception:
            try:
                temporary.unlink(
                    missing_ok=True
                )
            finally:
                raise

    @staticmethod
    def _denied(
        operation: ToolOperation,
        target: Path | str,
        error: Exception,
    ) -> ToolResult:

        return ToolResult(
            operation=operation,
            status=ToolStatus.DENIED,
            target=str(target),
            message=str(error),
        )

    @staticmethod
    def _failed(
        operation: ToolOperation,
        target: Path | str,
        error: Exception,
    ) -> ToolResult:

        return ToolResult(
            operation=operation,
            status=ToolStatus.FAILED,
            target=str(target),
            message=str(error),
        )