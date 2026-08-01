from __future__ import annotations

from validator.models import RecoveryReport


class RecoveryReportFormatter:
    """Human-readable recovery report."""

    @staticmethod
    def format(
        report: RecoveryReport,
    ) -> str:

        lines = [
            "DOOM Recovery Report",
            "=" * 40,
            f"Success: {report.success}",
            f"Rolled back: {report.rolled_back}",
            f"Message: {report.message}",
            "",
            (
                "Initial validation: "
                f"{report.initial_validation.status.value}"
            ),
        ]

        for check in (
            report.initial_validation.checks
        ):
            lines.append(
                f"  [{check.status.value.upper()}] "
                f"{check.name}: {check.message}"
            )

        if report.attempts:

            lines.extend(
                [
                    "",
                    "Repair attempts:",
                ]
            )

            for attempt in report.attempts:

                lines.append(
                    f"  Attempt {attempt.attempt}: "
                    f"{'APPLIED' if attempt.applied else 'FAILED'}"
                )

                lines.append(
                    f"    Diagnosis: "
                    f"{attempt.diagnosis.summary}"
                )

                lines.append(
                    f"    {attempt.message}"
                )

                if attempt.validation:
                    lines.append(
                        "    Validation: "
                        f"{attempt.validation.status.value}"
                    )

        lines.extend(
            [
                "",
                (
                    "Final validation: "
                    f"{report.final_validation.status.value}"
                ),
            ]
        )

        for check in (
            report.final_validation.checks
        ):
            lines.append(
                f"  [{check.status.value.upper()}] "
                f"{check.name}: {check.message}"
            )

        if report.failure_kind:
            lines.append(
                f"\nFailure kind: "
                f"{report.failure_kind.value}"
            )

        return "\n".join(
            lines
        )