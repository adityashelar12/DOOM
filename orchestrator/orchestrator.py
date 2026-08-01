from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from executor.executor import Executor
from executor.models import ExecutionStatus

from planner.models import (
    ExecutionPlan,
    PlanAction,
)
from planner.planner import Planner

from validator.models import ValidationStatus
from validator.recovery import RecoveryEngine
from validator.snapshot import WorkspaceSnapshot
from validator.validator import ValidationEngine

from orchestrator.models import (
    RunFailure,
    RunFailureKind,
    RunResult,
    RunStatus,
)
from events.bus import (
    NullListener,
    RunEventEmitter,
    RunListener,
)
from events.models import RunEventKind

from orchestrator.state import RunStateMachine


class Orchestrator:
    """
    Coordinates one complete autonomous DOOM transaction.

    It does not directly modify files or execute subprocesses.
    """

    MUTATING_ACTIONS = frozenset(
        {
            PlanAction.CREATE,
            PlanAction.MODIFY,
            PlanAction.DELETE,
        }
    )

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        planner: Planner,
        executor: Executor,
        validator: ValidationEngine,
        recovery: RecoveryEngine,
        listener: RunListener | None = None,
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

        self.planner = planner
        self.executor = executor
        self.validator = validator
        self.recovery = recovery

        self.listener = (
            listener
            if listener is not None
            else NullListener()
        )

    def run(
        self,
        objective: str,
        *,
        confirmed_steps: set[int] | None = None,
        validation_commands: list[list[str]] | None = None,
    ) -> RunResult:
        """
        Run one objective and report its outcome.

        This wrapper owns only observation. Every orchestration
        decision stays in _execute, which has ten exit paths;
        bracketing it here means start and finish are emitted
        exactly once regardless of which path is taken.
        """

        objective = objective.strip()

        if not objective:
            raise ValueError(
                "Objective cannot be empty."
            )

        run_id = str(
            uuid4()
        )

        emitter = RunEventEmitter(
            run_id,
            self.listener,
        )

        emitter.emit(
            RunEventKind.RUN_STARTED,
            status=RunStatus.CREATED.value,
            message=objective,
        )

        result = self._execute(
            run_id,
            objective,
            emitter,
            confirmed_steps=confirmed_steps,
            validation_commands=validation_commands,
        )

        emitter.emit(
            RunEventKind.RUN_FINISHED,
            status=result.status.value,
            message=(
                result.failure.message
                if result.failure is not None
                else "Run completed."
            ),
            payload={
                "success": result.success,
                "mutation_targets": (
                    result.mutation_targets
                ),
            },
        )

        return result

    def _execute(
        self,
        run_id: str,
        objective: str,
        emitter: RunEventEmitter,
        *,
        confirmed_steps: set[int] | None = None,
        validation_commands: list[list[str]] | None = None,
    ) -> RunResult:

        state = RunStateMachine(
            emitter=emitter
        )

        plan: ExecutionPlan | None = None
        execution = None
        validation = None
        recovery_report = None
        snapshot: WorkspaceSnapshot | None = None

        mutation_targets: list[str] = []

        commands = (
            validation_commands
            if validation_commands is not None
            else []
        )

        # ==================================================
        # 1. PLAN
        # ==================================================

        try:
            state.transition(
                RunStatus.PLANNING
            )

            plan_result = self.planner.plan(
                objective
            )

            # Planner.plan() may return either the plan itself
            # or the Phase 8 wrapper containing `.plan`.
            if isinstance(
                plan_result,
                ExecutionPlan,
            ):
                plan = plan_result

            else:
                candidate = getattr(
                    plan_result,
                    "plan",
                    None,
                )

                if not isinstance(
                    candidate,
                    ExecutionPlan,
                ):
                    raise TypeError(
                        "Planner did not return an "
                        "ExecutionPlan."
                    )

                plan = candidate

            state.transition(
                RunStatus.PLANNED
            )

        except Exception as exc:

            state.fail()

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=self._classify_infrastructure(
                        exc,
                        fallback=RunFailureKind.PLANNING,
                    ),
                    message=str(exc),
                ),
            )

        # ==================================================
        # 2. DETERMINE MUTATION BOUNDARY
        # ==================================================

        mutation_targets = (
            self._mutation_targets(
                plan
            )
        )

        # ==================================================
        # 3. SNAPSHOT
        # ==================================================

        if mutation_targets:

            try:
                snapshot = WorkspaceSnapshot(
                    self.root,
                    mutation_targets,
                )

                state.transition(
                    RunStatus.SNAPSHOTTED
                )

            except Exception as exc:

                state.fail()

                return self._result(
                    run_id=run_id,
                    objective=objective,
                    state=state,
                    plan=plan,
                    execution=execution,
                    validation=validation,
                    recovery=recovery_report,
                    mutation_targets=mutation_targets,
                    validation_commands=commands,
                    failure=RunFailure(
                        kind=RunFailureKind.SNAPSHOT,
                        message=str(exc),
                    ),
                )

        # ==================================================
        # 4. EXECUTE
        # ==================================================

        try:
            state.transition(
                RunStatus.EXECUTING
            )

            execution = self.executor.execute(
                plan,
                confirmed_steps=confirmed_steps,
                emitter=emitter,
            )

        except Exception as exc:

            # Executor-level infrastructure failure.
            #
            # If a snapshot exists, restore it because we
            # cannot prove what state execution left behind.
            rollback_error = self._safe_restore(
                snapshot
            )

            state.fail()

            message = str(exc)

            if rollback_error:
                message += (
                    f" Rollback also failed: "
                    f"{rollback_error}"
                )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=self._classify_infrastructure(
                        exc,
                        fallback=RunFailureKind.EXECUTION,
                    ),
                    message=message,
                ),
            )

        # ==================================================
        # 5. HANDLE POLICY / MODEL / TOOL EXECUTION FAILURE
        # ==================================================

        execution_failure = (
            self._execution_failure(
                execution
            )
        )

        if execution_failure is not None:

            rollback_error = self._safe_restore(
                snapshot
            )

            state.fail()

            message = execution_failure

            if rollback_error:
                message += (
                    f" Rollback also failed: "
                    f"{rollback_error}"
                )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=RunFailureKind.EXECUTION,
                    message=message,
                ),
            )

        # ==================================================
        # 6. VALIDATE
        # ==================================================

        try:
            state.transition(
                RunStatus.VALIDATING
            )

            validation = self.validator.validate(
                targets=mutation_targets,
                commands=commands,
            )

        except Exception as exc:

            rollback_error = self._safe_restore(
                snapshot
            )

            state.fail()

            message = str(exc)

            if rollback_error:
                message += (
                    f" Rollback also failed: "
                    f"{rollback_error}"
                )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=RunFailureKind.VALIDATION,
                    message=message,
                ),
            )

        # ==================================================
        # 7. VALIDATION PASSED
        # ==================================================

        if (
            validation.status
            == ValidationStatus.PASSED
        ):

            state.transition(
                RunStatus.COMPLETED
            )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=None,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=None,
            )

        # ==================================================
        # 8. VALIDATION FAILED — RECOVERY
        # ==================================================

        # Recovery requires a known-good snapshot.
        if snapshot is None:

            state.fail()

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=None,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=RunFailureKind.VALIDATION,
                    message=(
                        "Validation failed but no mutation "
                        "snapshot exists for recovery."
                    ),
                ),
            )

        try:
            state.transition(
                RunStatus.RECOVERING
            )

            recovery_report = (
                self.recovery.recover(
                    snapshot=snapshot,
                    targets=mutation_targets,
                    commands=commands,
                )
            )

        except Exception as exc:

            rollback_error = self._safe_restore(
                snapshot
            )

            state.fail()

            message = str(exc)

            if rollback_error:
                message += (
                    f" Rollback also failed: "
                    f"{rollback_error}"
                )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=RunFailure(
                    kind=self._classify_infrastructure(
                        exc,
                        fallback=RunFailureKind.RECOVERY,
                    ),
                    message=message,
                ),
            )

        # ==================================================
        # 9. RECOVERY SUCCEEDED
        # ==================================================

        if recovery_report.success:

            state.transition(
                RunStatus.COMPLETED
            )

            return self._result(
                run_id=run_id,
                objective=objective,
                state=state,
                plan=plan,
                execution=execution,
                validation=validation,
                recovery=recovery_report,
                mutation_targets=mutation_targets,
                validation_commands=commands,
                failure=None,
            )

        # ==================================================
        # 10. RECOVERY EXHAUSTED / ROLLED BACK
        # ==================================================

        state.fail()

        return self._result(
            run_id=run_id,
            objective=objective,
            state=state,
            plan=plan,
            execution=execution,
            validation=validation,
            recovery=recovery_report,
            mutation_targets=mutation_targets,
            validation_commands=commands,
            failure=RunFailure(
                kind=RunFailureKind.RECOVERY,
                message=recovery_report.message,
            ),
        )

    @classmethod
    def _mutation_targets(
        cls,
        plan: ExecutionPlan,
    ) -> list[str]:

        targets: list[str] = []
        seen: set[str] = set()

        for step in plan.steps:

            if (
                step.action
                not in cls.MUTATING_ACTIONS
            ):
                continue

            for target in step.targets:

                if target in seen:
                    continue

                seen.add(target)
                targets.append(target)

        return targets

    @staticmethod
    def _execution_failure(
        execution,
    ) -> str | None:

        failures: list[str] = []

        for result in execution.results:

            if result.status in {
                ExecutionStatus.FAILED,
                ExecutionStatus.DENIED,
                ExecutionStatus.SKIPPED,
            }:
                failures.append(
                    f"Step {result.step_id} "
                    f"{result.status.value}: "
                    f"{result.message}"
                )

        if not failures:
            return None

        return " | ".join(
            failures
        )

    @staticmethod
    def _safe_restore(
        snapshot: WorkspaceSnapshot | None,
    ) -> str | None:

        if snapshot is None:
            return None

        try:
            snapshot.restore()
            return None

        except Exception as exc:
            return str(exc)

    @staticmethod
    def _classify_infrastructure(
        error: Exception,
        *,
        fallback: RunFailureKind,
    ) -> RunFailureKind:

        message = str(
            error
        ).lower()

        infrastructure_markers = (
            "ollama",
            "connection",
            "connection refused",
            "failed to connect",
            "model not found",
            "timed out",
            "timeout",
        )

        if any(
            marker in message
            for marker in infrastructure_markers
        ):
            return RunFailureKind.INFRASTRUCTURE

        return fallback

    @staticmethod
    def _result(
        *,
        run_id: str,
        objective: str,
        state: RunStateMachine,
        plan: ExecutionPlan | None,
        execution,
        validation,
        recovery,
        mutation_targets: list[str],
        validation_commands: list[list[str]],
        failure: RunFailure | None,
    ) -> RunResult:

     return RunResult(
    run_id=run_id,
    objective=objective,
    status=state.status,
    success=(
        state.status
        == RunStatus.COMPLETED
    ),
    plan=plan,
    execution=execution,
    validation=validation,
    recovery=recovery,
    mutation_targets=mutation_targets,
    validation_commands=validation_commands,
    failure=failure,
)