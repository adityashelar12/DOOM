from __future__ import annotations

from pathlib import Path

from events.bus import RunEventEmitter
from events.models import RunEventKind

from planner.llm import LLMClient
from planner.models import (
    ExecutionPlan,
    PlanAction,
    PlanStep,
)

from tools.models import ToolStatus
from tools.registry import ToolRegistry

from executor.action import ActionParser
from executor.command import (
    CommandExecutor,
    CommandPolicyError,
)
from executor.models import (
    ActionType,
    ExecutionAction,
    ExecutionReport,
    ExecutionStatus,
    StepExecutionResult,
)
from executor.policy import (
    ExecutionPolicy,
    ExecutionPolicyError,
)
from executor.prompts import (
    EXECUTOR_SYSTEM_PROMPT,
    build_executor_prompt,
)


class Executor:
    """Executes validated plans through controlled tools."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        llm: LLMClient,
        command_timeout: int = 120,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.llm = llm

        self.tools = ToolRegistry(
            self.root
        )

        self.commands = CommandExecutor(
            self.root,
            timeout=command_timeout,
        )

        self.policy = ExecutionPolicy()

    def execute(
        self,
        plan: ExecutionPlan,
        *,
        confirmed_steps: set[int] | None = None,
        emitter: RunEventEmitter | None = None,
    ) -> ExecutionReport:

        confirmations = (
            confirmed_steps
            if confirmed_steps is not None
            else set()
        )

        results: list[
            StepExecutionResult
        ] = []

        completed: dict[
            int,
            ExecutionStatus,
        ] = {}

        def record(
            result: StepExecutionResult,
        ) -> None:
            """
            Retire one step.

            A step can finish by being skipped, denied, failing
            or succeeding. Routing all four through here keeps
            bookkeeping and observation in a single place.
            """

            results.append(result)

            completed[result.step_id] = (
                result.status
            )

            if emitter is not None:
                emitter.emit(
                    RunEventKind.STEP_COMPLETED,
                    message=result.message,
                    payload={
                        "step_id": result.step_id,
                        "status": result.status.value,
                        "action": result.action.value,
                        "target": result.target,
                        "diff": result.diff,
                    },
                )

        for step in plan.steps:

            if emitter is not None:
                emitter.emit(
                    RunEventKind.STEP_STARTED,
                    message=step.description,
                    payload={
                        "step_id": step.id,
                        "action": step.action.value,
                        "targets": step.targets,
                    },
                )

            if not self._dependencies_succeeded(
                step,
                completed,
            ):
                result = StepExecutionResult(
                    step_id=step.id,
                    status=ExecutionStatus.SKIPPED,
                    action=ActionType.NONE,
                    message=(
                        "Skipped because a dependency "
                        "did not succeed."
                    ),
                )

                record(result)
                continue

            if (
                step.requires_confirmation
                and step.id not in confirmations
            ):
                result = StepExecutionResult(
                    step_id=step.id,
                    status=ExecutionStatus.DENIED,
                    action=ActionType.NONE,
                    message=(
                        "Step requires explicit confirmation."
                    ),
                )

                record(result)
                continue

            try:
                result = self._execute_step(
                    step,
                    confirmed=(
                        step.id in confirmations
                    ),
                )

            except Exception as exc:
                result = StepExecutionResult(
                    step_id=step.id,
                    status=ExecutionStatus.FAILED,
                    action=ActionType.NONE,
                    message=str(exc),
                )

            record(result)

        success = all(
            result.status == ExecutionStatus.SUCCESS
            for result in results
        )

        return ExecutionReport(
            objective=plan.objective,
            results=results,
            success=success,
        )

    def _execute_step(
        self,
        step: PlanStep,
        *,
        confirmed: bool,
    ) -> StepExecutionResult:

        current_state = self._current_state(
            step
        )

        response = self.llm.generate(
            system=EXECUTOR_SYSTEM_PROMPT,
            prompt=build_executor_prompt(
                step,
                current_state,
            ),
        )

        action = ActionParser.parse(
            response.content
        )

        self.policy.validate(
            step,
            action,
        )

        return self._dispatch(
            step,
            action,
            confirmed=confirmed,
        )

    def _current_state(
        self,
        step: PlanStep,
    ) -> str:

        if not step.targets:
            return (
                "No filesystem targets were approved "
                "for this step."
            )

        sections: list[str] = []

        for target in step.targets:

            result = self.tools.filesystem.read(
                target
            )

            if result.status == ToolStatus.SUCCESS:
                sections.append(
                    f"FILE: {target}\n"
                    f"{result.content or ''}"
                )

            elif (
                step.action == PlanAction.CREATE
                and result.status
                == ToolStatus.FAILED
            ):
                sections.append(
                    f"FILE: {target}\n"
                    "[FILE DOES NOT EXIST]"
                )

            else:
                sections.append(
                    f"FILE: {target}\n"
                    f"[UNAVAILABLE: {result.message}]"
                )

        return "\n\n".join(
            sections
        )

    def _dispatch(
        self,
        step: PlanStep,
        action: ExecutionAction,
        *,
        confirmed: bool,
    ) -> StepExecutionResult:

        if action.action == ActionType.NONE:
            return StepExecutionResult(
                step_id=step.id,
                status=ExecutionStatus.SUCCESS,
                action=action.action,
                message=action.explanation,
            )

        if action.action == ActionType.READ:
            result = self.tools.filesystem.read(
                action.target or ""
            )

            return self._tool_result(
                step,
                action,
                result.status,
                result.message,
                target=result.target,
                output=result.content,
            )

        if action.action == ActionType.CREATE:
            result = self.tools.filesystem.create(
                action.target or "",
                action.content or "",
            )

            return self._tool_result(
                step,
                action,
                result.status,
                result.message,
                target=result.target,
                diff=result.diff,
            )

        if action.action == ActionType.PATCH:
            result = self.tools.patch.replace(
                action.target or "",
                old=action.old or "",
                new=action.new or "",
                expected_occurrences=(
                    action.expected_occurrences
                ),
            )

            return self._tool_result(
                step,
                action,
                result.status,
                result.message,
                target=result.target,
                diff=result.diff,
            )

        if action.action == ActionType.DELETE:
            result = self.tools.filesystem.delete(
                action.target or "",
                confirmed=confirmed,
            )

            return self._tool_result(
                step,
                action,
                result.status,
                result.message,
                target=result.target,
                diff=result.diff,
            )

        if action.action == ActionType.COMMAND:
            try:
                command_result = (
                    self.commands.run(
                        action.command or []
                    )
                )

            except (
                CommandPolicyError,
                RuntimeError,
            ) as exc:
                return StepExecutionResult(
                    step_id=step.id,
                    status=ExecutionStatus.DENIED,
                    action=action.action,
                    message=str(exc),
                )

            output = (
                command_result.stdout
                + command_result.stderr
            )

            status = (
                ExecutionStatus.SUCCESS
                if command_result.returncode == 0
                else ExecutionStatus.FAILED
            )

            return StepExecutionResult(
                step_id=step.id,
                status=status,
                action=action.action,
                message=(
                    "Command completed with "
                    f"exit code "
                    f"{command_result.returncode}."
                ),
                output=output,
            )

        raise ExecutionPolicyError(
            f"Unsupported action: {action.action}"
        )

    @staticmethod
    def _dependencies_succeeded(
        step: PlanStep,
        completed: dict[
            int,
            ExecutionStatus,
        ],
    ) -> bool:

        return all(
            completed.get(dependency)
            == ExecutionStatus.SUCCESS
            for dependency
            in step.depends_on
        )

    @staticmethod
    def _tool_result(
        step: PlanStep,
        action: ExecutionAction,
        status: ToolStatus,
        message: str,
        *,
        target: str | None = None,
        diff: str | None = None,
        output: str | None = None,
    ) -> StepExecutionResult:

        status_map = {
            ToolStatus.SUCCESS:
                ExecutionStatus.SUCCESS,

            ToolStatus.NO_CHANGE:
                ExecutionStatus.SUCCESS,

            ToolStatus.DENIED:
                ExecutionStatus.DENIED,

            ToolStatus.FAILED:
                ExecutionStatus.FAILED,
        }

        return StepExecutionResult(
            step_id=step.id,
            status=status_map[status],
            action=action.action,
            message=message,
            target=target,
            diff=diff,
            output=output,
        )