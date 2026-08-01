from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


class CommandPolicyError(PermissionError):
    """Command is not permitted by the V1 executor."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class CommandExecutor:
    """Controlled subprocess execution for tests and validation."""

    ALLOWED_EXECUTABLES = frozenset(
        {
            "python",
            "python3",
            "pytest",
        }
    )

    FORBIDDEN_ARGUMENTS = frozenset(
        {
            "-c",
            "--command",
        }
    )

    INTERPRETER_NAMES = frozenset(
        {
            "python",
            "python3",
        }
    )

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        timeout: int = 120,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        if timeout <= 0:
            raise ValueError(
                "timeout must be greater than zero."
            )

        self.timeout = timeout

    def run(
        self,
        command: list[str],
    ) -> CommandResult:

        self._validate(command)

        resolved = self._resolve(command)

        try:
            completed = subprocess.run(
                resolved,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                shell=False,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Command timed out after "
                f"{self.timeout} seconds."
            ) from exc

        except OSError as exc:
            raise RuntimeError(
                f"Command execution failed: {exc}"
            ) from exc

        return CommandResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    @staticmethod
    def _resolve(
        command: list[str],
    ) -> list[str]:
        """
        Bind interpreter commands to the running interpreter.

        DOOM must execute against the environment it was
        launched with. Resolving "python" through PATH makes
        every validation verdict depend on the caller's shell,
        which is not deterministic.

        Runs only after _validate has approved the command.
        """

        executable = Path(
            command[0]
        ).name

        if executable in CommandExecutor.INTERPRETER_NAMES:
            return [
                sys.executable,
                *command[1:],
            ]

        if executable == "pytest":
            return [
                sys.executable,
                "-m",
                "pytest",
                *command[1:],
            ]

        return list(command)

    def _validate(
        self,
        command: list[str],
    ) -> None:

        if not command:
            raise CommandPolicyError(
                "Empty command denied."
            )

        executable = Path(
            command[0]
        ).name

        if executable not in self.ALLOWED_EXECUTABLES:
            raise CommandPolicyError(
                f"Executable not allowed: {executable}"
            )

        for argument in command[1:]:
            if argument in self.FORBIDDEN_ARGUMENTS:
                raise CommandPolicyError(
                    f"Command argument denied: {argument}"
                )

            if "\n" in argument or "\r" in argument:
                raise CommandPolicyError(
                    "Multiline command arguments denied."
                )