from __future__ import annotations

from datetime import UTC, datetime

from orchestrator.models import RunResult

from session.models import (
    Decision,
    FileOperation,
    ModifiedFile,
    SessionMemory,
    SessionRun,
    TodoItem,
)


class MemoryEngine:
    """
    Updates engineering memory from completed
    orchestrator runs.
    """

    def __init__(
        self,
        memory: SessionMemory,
    ) -> None:
        self.memory = memory

    # --------------------------------------------------
    # Public
    # --------------------------------------------------

    def record_run(
        self,
        result: RunResult,
    ) -> SessionRun:

        self.memory.current_objective = result.objective

        if result.success:

            self.memory.successful_runs += 1

            if (
                result.objective
                not in self.memory.completed_objectives
            ):
                self.memory.completed_objectives.append(
                    result.objective
                )

        else:
            self.memory.failed_runs += 1

        self._record_modified_files(result)
        self._record_repairs(result)

        now = datetime.now(UTC)

        return SessionRun(
            run_id=result.run_id,
            objective=result.objective,
            success=result.success,
            modified_files=result.mutation_targets.copy(),
            started_at=now,
            completed_at=now,
        )

    # --------------------------------------------------
    # Decisions
    # --------------------------------------------------

    def add_decision(
        self,
        title: str,
        description: str,
    ) -> None:

        self.memory.decisions.append(
            Decision(
                title=title,
                description=description,
            )
        )

    # --------------------------------------------------
    # TODOs
    # --------------------------------------------------

    def add_todo(
        self,
        description: str,
    ) -> None:

        self.memory.todos.append(
            TodoItem(
                description=description,
            )
        )

    def complete_todo(
        self,
        todo_id: str,
    ) -> bool:

        for todo in self.memory.todos:

            if todo.id == todo_id:
                todo.completed = True
                return True

        return False

    # --------------------------------------------------
    # Internals
    # --------------------------------------------------

    def _record_modified_files(
        self,
        result: RunResult,
    ) -> None:

        existing = {
            file.path
            for file in self.memory.modified_files
        }

        for path in result.mutation_targets:

            if path in existing:
                continue

            self.memory.modified_files.append(
                ModifiedFile(
                    path=path,
                    operation=FileOperation.MODIFIED,
                )
            )

    def _record_repairs(
        self,
        result: RunResult,
    ) -> None:

        if result.recovery is None:
            return

        if result.recovery.success:
            self.memory.successful_repairs += 1
        else:
            self.memory.failed_repairs += 1

    # --------------------------------------------------
    # Queries
    # --------------------------------------------------

    @property
    def completed_objectives(
        self,
    ) -> list[str]:

        return list(
            self.memory.completed_objectives
        )

    @property
    def modified_files(
        self,
    ) -> list[str]:

        return [
            file.path
            for file in self.memory.modified_files
        ]

    @property
    def outstanding_todos(
        self,
    ) -> list[TodoItem]:

        return [
            todo
            for todo in self.memory.todos
            if not todo.completed
        ]

    @property
    def completed_todos(
        self,
    ) -> list[TodoItem]:

        return [
            todo
            for todo in self.memory.todos
            if todo.completed
        ]