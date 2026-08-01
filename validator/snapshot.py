from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tools.policy import ToolPolicy


class SnapshotError(RuntimeError):
    """Snapshot creation or restoration failed."""


@dataclass(frozen=True, slots=True)
class FileSnapshot:
    path: str
    existed: bool
    content: bytes | None
    mode: int | None


class WorkspaceSnapshot:
    """
    Recoverable snapshot of explicitly selected workspace files.

    V1 intentionally snapshots files rather than arbitrary directories.
    """

    def __init__(
        self,
        workspace_root: Path | str,
        targets: list[str],
    ) -> None:

        self.policy = ToolPolicy(
            workspace_root
        )

        self._files: dict[
            str,
            FileSnapshot,
        ] = {}

        seen: set[str] = set()

        for target in targets:
            path = self.policy.resolve(
                target,
                allow_missing=True,
            )

            relative = self.policy.relative(
                path
            )

            if relative in seen:
                continue

            seen.add(relative)

            if path.exists():
                if not path.is_file():
                    raise SnapshotError(
                        f"Snapshot target is not a file: "
                        f"{relative}"
                    )

                self.policy.validate_read_size(
                    path
                )

                self._files[relative] = FileSnapshot(
                    path=relative,
                    existed=True,
                    content=path.read_bytes(),
                    mode=path.stat().st_mode,
                )

            else:
                self._files[relative] = FileSnapshot(
                    path=relative,
                    existed=False,
                    content=None,
                    mode=None,
                )

    @property
    def targets(
        self,
    ) -> tuple[str, ...]:
        return tuple(
            self._files.keys()
        )

    def restore(
        self,
    ) -> None:
        """
        Restore every captured target to its pre-execution state.
        """

        for snapshot in self._files.values():

            path = self.policy.resolve(
                snapshot.path,
                allow_missing=True,
            )

            if snapshot.existed:

                if snapshot.content is None:
                    raise SnapshotError(
                        f"Missing snapshot content: "
                        f"{snapshot.path}"
                    )

                path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                self._atomic_write_bytes(
                    path,
                    snapshot.content,
                )

                if snapshot.mode is not None:
                    path.chmod(
                        snapshot.mode
                    )

            else:
                if path.exists():

                    if not path.is_file():
                        raise SnapshotError(
                            "Rollback refuses to remove "
                            f"non-file target: {snapshot.path}"
                        )

                    path.unlink()

    @staticmethod
    def _atomic_write_bytes(
        path: Path,
        content: bytes,
    ) -> None:

        import os
        import tempfile

        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".doomrollback",
            dir=path.parent,
        )

        temporary = Path(
            temporary_name
        )

        try:
            with os.fdopen(
                fd,
                "wb",
            ) as file:
                file.write(content)
                file.flush()
                os.fsync(
                    file.fileno()
                )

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