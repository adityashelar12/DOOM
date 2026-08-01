from __future__ import annotations

import py_compile
import tempfile
from pathlib import Path

from executor.command import (
    CommandExecutor,
    CommandPolicyError,
)

from validator.models import (
    ValidationCheck,
    ValidationResult,
    ValidationStatus,
)


class ValidationEngine:
    """Deterministic post-execution validation."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        command_timeout: int = 120,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.commands = CommandExecutor(
            self.root,
            timeout=command_timeout,
        )

    def validate(
        self,
        *,
        targets: list[str],
        commands: list[list[str]] | None = None,
    ) -> ValidationResult:

        checks: list[
            ValidationCheck
        ] = []

        for target in targets:

            path = (
                self.root
                / target
            ).resolve()

            try:
                path.relative_to(
                    self.root
                )

            except ValueError:
                checks.append(
                    ValidationCheck(
                        name=f"syntax:{target}",
                        status=ValidationStatus.FAILED,
                        message=(
                            "Validation target escapes workspace."
                        ),
                    )
                )
                continue

            if path.suffix != ".py":
                continue

            if not path.exists():
                checks.append(
                    ValidationCheck(
                        name=f"syntax:{target}",
                        status=ValidationStatus.FAILED,
                        message="Python target does not exist.",
                    )
                )
                continue

            if not path.is_file():
                checks.append(
                    ValidationCheck(
                        name=f"syntax:{target}",
                        status=ValidationStatus.FAILED,
                        message="Python target is not a file.",
                    )
                )
                continue

            checks.append(
                self._compile_python(
                    path,
                    target,
                )
            )

        for index, command in enumerate(
            commands or [],
            start=1,
        ):
            checks.append(
                self._run_command(
                    command,
                    index,
                )
            )

        status = (
            ValidationStatus.PASSED
            if all(
                check.status
                == ValidationStatus.PASSED
                for check in checks
            )
            else ValidationStatus.FAILED
        )

        return ValidationResult(
            status=status,
            checks=checks,
        )

    @staticmethod
    def _compile_python(
        path: Path,
        relative: str,
    ) -> ValidationCheck:

        temporary_path: str | None = None

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".pyc",
                delete=False,
            ) as temporary:
                temporary_path = temporary.name

            py_compile.compile(
                str(path),
                cfile=temporary_path,
                doraise=True,
            )

            return ValidationCheck(
                name=f"syntax:{relative}",
                status=ValidationStatus.PASSED,
                message="Python syntax valid.",
            )

        except py_compile.PyCompileError as exc:

            return ValidationCheck(
                name=f"syntax:{relative}",
                status=ValidationStatus.FAILED,
                message="Python syntax invalid.",
                output=str(exc),
            )

        except OSError as exc:

            return ValidationCheck(
                name=f"syntax:{relative}",
                status=ValidationStatus.FAILED,
                message="Python validation failed.",
                output=str(exc),
            )

        finally:
            if temporary_path:
                Path(
                    temporary_path
                ).unlink(
                    missing_ok=True
                )

    def _run_command(
        self,
        command: list[str],
        index: int,
    ) -> ValidationCheck:

        name = (
            f"command:{index}:"
            + " ".join(command)
        )

        try:
            result = self.commands.run(
                command
            )

        except CommandPolicyError as exc:

            return ValidationCheck(
                name=name,
                status=ValidationStatus.FAILED,
                message="Validation command denied.",
                output=str(exc),
            )

        except RuntimeError as exc:

            return ValidationCheck(
                name=name,
                status=ValidationStatus.FAILED,
                message="Validation command failed to run.",
                output=str(exc),
            )

        output = (
            result.stdout
            + result.stderr
        )

        if result.returncode == 0:
            return ValidationCheck(
                name=name,
                status=ValidationStatus.PASSED,
                message="Validation command passed.",
                output=output,
            )

        return ValidationCheck(
            name=name,
            status=ValidationStatus.FAILED,
            message=(
                "Validation command returned "
                f"exit code {result.returncode}."
            ),
            output=output,
        )