from __future__ import annotations

from orchestrator.models import RunResult


class RunReportFormatter:
    """Human-readable report for a complete DOOM run."""

    @staticmethod
    def format(
        result: RunResult,
    ) -> str:

        lines = [
            "DOOM Autonomous Run",
            "=" * 60,
            f"Run ID   : {result.run_id}",
            f"Objective: {result.objective}",
            f"Status   : {result.status.value.upper()}",
            f"Success  : {result.success}",
            "",
        ]

        # --------------------------------------------------
        # PLAN
        # --------------------------------------------------

        if result.plan:

            lines.append("Plan")
            lines.append("-" * 60)

            for step in result.plan.steps:

                targets = (
                    ", ".join(step.targets)
                    if step.targets
                    else "-"
                )

                lines.append(
                    f"[{step.id}] "
                    f"{step.action.value.upper()} "
                    f"→ {step.description}"
                )

                lines.append(
                    f"    targets: {targets}"
                )

            lines.append("")

        # --------------------------------------------------
        # MUTATION BOUNDARY
        # --------------------------------------------------

        lines.append("Mutation targets")
        lines.append("-" * 60)

        if result.mutation_targets:

            for target in result.mutation_targets:
                lines.append(
                    f"  {target}"
                )

        else:
            lines.append(
                "  None"
            )

        lines.append("")

        # --------------------------------------------------
        # EXECUTION
        # --------------------------------------------------

        if result.execution:

            lines.append("Execution")
            lines.append("-" * 60)

            for step in result.execution.results:

                lines.append(
                    f"[{step.step_id}] "
                    f"{step.status.value.upper()} "
                    f"{step.action.value.upper()} "
                    f"→ {step.message}"
                )

                if step.target:
                    lines.append(
                        f"    target: {step.target}"
                    )

                if step.diff:
                    lines.append(
                        "    diff generated"
                    )

            lines.append("")

        # --------------------------------------------------
        # VALIDATION
        # --------------------------------------------------

        if result.validation:

            lines.append("Validation")
            lines.append("-" * 60)

            lines.append(
                "Status: "
                f"{result.validation.status.value.upper()}"
            )

            for check in result.validation.checks:

                lines.append(
                    f"  [{check.status.value.upper()}] "
                    f"{check.name}"
                )

                lines.append(
                    f"      {check.message}"
                )

            lines.append("")

        # --------------------------------------------------
        # RECOVERY
        # --------------------------------------------------

        if result.recovery:

            lines.append("Recovery")
            lines.append("-" * 60)

            lines.append(
                f"Success    : "
                f"{result.recovery.success}"
            )

            lines.append(
                f"Rolled back: "
                f"{result.recovery.rolled_back}"
            )

            lines.append(
                f"Attempts   : "
                f"{len(result.recovery.attempts)}"
            )

            for attempt in result.recovery.attempts:

                lines.append(
                    f"  Attempt {attempt.attempt}: "
                    f"{'APPLIED' if attempt.applied else 'FAILED'}"
                )

                lines.append(
                    f"      {attempt.message}"
                )

            lines.append("")

        # --------------------------------------------------
        # FAILURE
        # --------------------------------------------------

        if result.failure:

            lines.append("Failure")
            lines.append("-" * 60)

            lines.append(
                f"Kind   : "
                f"{result.failure.kind.value}"
            )

            lines.append(
                f"Message: "
                f"{result.failure.message}"
            )

            lines.append("")

        lines.append("=" * 60)

        if result.success:
            lines.append(
                "✓ DOOM RUN COMPLETED"
            )
        else:
            lines.append(
                "✗ DOOM RUN FAILED"
            )

        return "\n".join(
            lines
        )