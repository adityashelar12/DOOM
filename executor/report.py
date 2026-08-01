from __future__ import annotations

from executor.models import ExecutionReport


class ExecutionReportFormatter:
    """Human-readable execution report."""

    @staticmethod
    def format(
        report: ExecutionReport,
    ) -> str:

        lines = [
            f"Objective: {report.objective}",
            f"Success: {report.success}",
            "",
        ]

        for result in report.results:
            lines.append(
                f"[{result.step_id}] "
                f"{result.status.value.upper()} "
                f"{result.action.value.upper()}"
            )

            lines.append(
                f"  {result.message}"
            )

            if result.target:
                lines.append(
                    f"  Target: {result.target}"
                )

            if result.diff:
                lines.append(
                    "  Diff:"
                )
                lines.extend(
                    f"    {line}"
                    for line
                    in result.diff.splitlines()
                )

            if result.output:
                lines.append(
                    "  Output:"
                )
                lines.extend(
                    f"    {line}"
                    for line
                    in result.output.splitlines()
                )

            lines.append("")

        return "\n".join(lines)