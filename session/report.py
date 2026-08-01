from __future__ import annotations

from session.models import SessionResult


class SessionReport:
    """
    Generates human-readable reports for a session.
    """

    def __init__(
        self,
        session: SessionResult,
    ) -> None:

        self.session = session

    def text(self) -> str:

        memory = self.session.memory

        lines: list[str] = []

        lines.append("=" * 60)
        lines.append("DOOM Session Report")
        lines.append("=" * 60)
        lines.append(f"Session ID : {self.session.session_id}")
        lines.append(f"Status     : {self.session.status.value}")
        lines.append(f"Started    : {self.session.started_at.isoformat()}")
        lines.append(f"Updated    : {self.session.updated_at.isoformat()}")
        lines.append("")

        lines.append("Execution")
        lines.append("-" * 60)
        lines.append(f"Total Runs         : {len(self.session.runs)}")
        lines.append(f"Successful Runs    : {memory.successful_runs}")
        lines.append(f"Failed Runs        : {memory.failed_runs}")
        lines.append(f"Successful Repairs : {memory.successful_repairs}")
        lines.append(f"Failed Repairs     : {memory.failed_repairs}")
        lines.append("")

        lines.append("Completed Objectives")
        lines.append("-" * 60)

        if memory.completed_objectives:
            for objective in memory.completed_objectives:
                lines.append(f"✓ {objective}")
        else:
            lines.append("None")

        lines.append("")

        lines.append("Modified Files")
        lines.append("-" * 60)

        if memory.modified_files:
            for file in memory.modified_files:
                lines.append(
                    f"{file.operation.value.upper():8} {file.path}"
                )
        else:
            lines.append("None")

        lines.append("")

        lines.append("Outstanding TODOs")
        lines.append("-" * 60)

        todos = [
            todo
            for todo in memory.todos
            if not todo.completed
        ]

        if todos:
            for todo in todos:
                lines.append(f"- {todo.description}")
        else:
            lines.append("None")

        lines.append("")

        lines.append("Completed TODOs")
        lines.append("-" * 60)

        completed = [
            todo
            for todo in memory.todos
            if todo.completed
        ]

        if completed:
            for todo in completed:
                lines.append(f"✓ {todo.description}")
        else:
            lines.append("None")

        lines.append("")

        lines.append("Engineering Decisions")
        lines.append("-" * 60)

        if memory.decisions:
            for decision in memory.decisions:
                lines.append(
                    f"* {decision.title}"
                )
                lines.append(
                    f"  {decision.description}"
                )
                lines.append("")
        else:
            lines.append("None")

        return "\n".join(lines)