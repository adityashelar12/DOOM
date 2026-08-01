from __future__ import annotations

from pathlib import Path

from tools.filesystem import FileSystemTool
from tools.models import (
    ToolOperation,
    ToolResult,
    ToolStatus,
)
from tools.policy import ToolPolicy


class PatchTool:
    """Applies deterministic exact-text patches."""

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

        self.filesystem = FileSystemTool(
            workspace_root,
            policy=self.policy,
        )

    def replace(
        self,
        target: Path | str,
        *,
        old: str,
        new: str,
        expected_occurrences: int = 1,
    ) -> ToolResult:

        if not old:
            return ToolResult(
                operation=ToolOperation.PATCH,
                status=ToolStatus.FAILED,
                target=str(target),
                message="Patch old text cannot be empty.",
            )

        if expected_occurrences <= 0:
            return ToolResult(
                operation=ToolOperation.PATCH,
                status=ToolStatus.FAILED,
                target=str(target),
                message=(
                    "expected_occurrences must be greater than zero."
                ),
            )

        read_result = self.filesystem.read(
            target
        )

        if read_result.status != ToolStatus.SUCCESS:
            return ToolResult(
                operation=ToolOperation.PATCH,
                status=read_result.status,
                target=read_result.target,
                message=read_result.message,
            )

        content = read_result.content or ""

        occurrences = content.count(old)

        if occurrences != expected_occurrences:
            return ToolResult(
                operation=ToolOperation.PATCH,
                status=ToolStatus.FAILED,
                target=read_result.target,
                message=(
                    "Patch precondition failed: "
                    f"expected {expected_occurrences} occurrence(s), "
                    f"found {occurrences}."
                ),
                metadata={
                    "expected_occurrences": expected_occurrences,
                    "actual_occurrences": occurrences,
                },
            )

        updated = content.replace(
            old,
            new,
            expected_occurrences,
        )

        if updated == content:
            return ToolResult(
                operation=ToolOperation.PATCH,
                status=ToolStatus.NO_CHANGE,
                target=read_result.target,
                message="Patch produced no change.",
                diff="",
            )

        write_result = self.filesystem.write(
            target,
            updated,
        )

        return ToolResult(
            operation=ToolOperation.PATCH,
            status=write_result.status,
            target=write_result.target,
            message=write_result.message,
            diff=write_result.diff,
            metadata={
                **write_result.metadata,
                "replacements": expected_occurrences,
            },
        )