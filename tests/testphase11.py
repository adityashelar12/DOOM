from __future__ import annotations

import json
import shutil
from pathlib import Path

from planner.llm import (
    LLMClient,
    LLMResponse,
)

from validator.models import (
    ValidationStatus,
    FailureKind,
)
from validator.snapshot import WorkspaceSnapshot
from validator.validator import ValidationEngine
from validator.recovery import RecoveryEngine


# ============================================================
# Fake repair model — repairs broken code correctly
# ============================================================

class SuccessfulRepairLLM(LLMClient):

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        # Diagnosis request
        if "failure diagnosis component" in system:

            response = {
                "failure_kind": "validation_failure",
                "summary": (
                    "The return expression contains "
                    "invalid Python syntax."
                ),
                "evidence": (
                    "Python compilation failed."
                ),
            }

        # Repair request
        else:

            response = {
                "target": "sandbox_phase11/calculator.py",
                "old": "    return a +\n",
                "new": "    return a + b\n",
                "expected_occurrences": 1,
                "explanation": (
                    "Restore the valid addition expression."
                ),
            }

        return LLMResponse(
            content=json.dumps(response),
            model="successful-repair-model",
        )


# ============================================================
# Fake repair model — keeps producing useless repairs
# ============================================================

class FailingRepairLLM(LLMClient):

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        if "failure diagnosis component" in system:

            response = {
                "failure_kind": "validation_failure",
                "summary": (
                    "The Python source contains "
                    "invalid syntax."
                ),
                "evidence": (
                    "Compilation failed."
                ),
            }

        else:

            # Deliberately stale/nonexistent old text.
            # PatchTool must refuse this.
            response = {
                "target": "sandbox_phase11/calculator.py",
                "old": "THIS TEXT DOES NOT EXIST",
                "new": "still useless",
                "expected_occurrences": 1,
                "explanation": (
                    "Deliberately invalid repair."
                ),
            }

        return LLMResponse(
            content=json.dumps(response),
            model="failing-repair-model",
        )


def write_good_calculator(
    target: Path,
) -> str:

    content = (
        "def add(a, b):\n"
        "    return a + b\n"
    )

    target.write_text(
        content,
        encoding="utf-8",
    )

    return content


def main() -> None:

    root = Path.cwd()

    sandbox = (
        root
        / "sandbox_phase11"
    )

    target = (
        sandbox
        / "calculator.py"
    )

    relative_target = (
        "sandbox_phase11/calculator.py"
    )

    print("=" * 60)
    print("DOOM Phase 11 — Validation & Recovery Test")
    print("=" * 60)

    if sandbox.exists():
        shutil.rmtree(
            sandbox
        )

    sandbox.mkdir()

    try:

        # ==================================================
        # TEST 1 — Deterministic syntax validation
        # ==================================================

        print(
            "\n[1] Testing deterministic validation..."
        )

        good_content = write_good_calculator(
            target
        )

        validator = ValidationEngine(
            root
        )

        result = validator.validate(
            targets=[
                relative_target
            ]
        )

        assert result.status == ValidationStatus.PASSED
        assert result.passed
        assert result.checks
        assert result.checks[0].passed

        print("✓ Valid Python accepted")
        print("✓ No model required")

        # ==================================================
        # TEST 2 — Broken syntax detection
        # ==================================================

        print(
            "\n[2] Testing broken-code detection..."
        )

        target.write_text(
            (
                "def add(a, b):\n"
                "    return a +\n"
            ),
            encoding="utf-8",
        )

        result = validator.validate(
            targets=[
                relative_target
            ]
        )

        assert result.status == ValidationStatus.FAILED
        assert not result.passed

        print("✓ Invalid Python detected")
        print("✓ Validation failure recorded")

        # Restore good state before snapshot test.
        target.write_text(
            good_content,
            encoding="utf-8",
        )

        # ==================================================
        # TEST 3 — Snapshot restoration
        # ==================================================

        print(
            "\n[3] Testing deterministic snapshot rollback..."
        )

        snapshot = WorkspaceSnapshot(
            root,
            [
                relative_target
            ],
        )

        original_bytes = (
            target.read_bytes()
        )

        target.write_text(
            "completely broken !!!",
            encoding="utf-8",
        )

        assert (
            target.read_bytes()
            != original_bytes
        )

        snapshot.restore()

        assert (
            target.read_bytes()
            == original_bytes
        )

        print("✓ Snapshot captured")
        print("✓ Original bytes restored")

        # ==================================================
        # TEST 4 — Successful autonomous repair
        # ==================================================

        print(
            "\n[4] Testing bounded autonomous repair..."
        )

        # Snapshot known-good version FIRST.
        repair_snapshot = WorkspaceSnapshot(
            root,
            [
                relative_target
            ],
        )

        # Simulate Phase 10 introducing bad code.
        target.write_text(
            (
                "def add(a, b):\n"
                "    return a +\n"
            ),
            encoding="utf-8",
        )

        recovery = RecoveryEngine(
            root,
            llm=SuccessfulRepairLLM(),
            max_repair_attempts=3,
        )

        report = recovery.recover(
            snapshot=repair_snapshot,
            targets=[
                relative_target
            ],
        )

        assert report.success
        assert not report.rolled_back

        assert (
            report.initial_validation.status
            == ValidationStatus.FAILED
        )

        assert (
            report.final_validation.status
            == ValidationStatus.PASSED
        )

        assert len(report.attempts) == 1
        assert report.attempts[0].applied

        repaired = target.read_text(
            encoding="utf-8"
        )

        assert repaired == good_content

        print("✓ Failure diagnosed")
        print("✓ Exact repair patch applied")
        print("✓ Re-validation passed")
        print("✓ Repaired state retained")

        # ==================================================
        # TEST 5 — Repair budget + rollback
        # ==================================================

        print(
            "\n[5] Testing repair exhaustion and rollback..."
        )

        # Known-good starting state.
        target.write_text(
            good_content,
            encoding="utf-8",
        )

        rollback_snapshot = WorkspaceSnapshot(
            root,
            [
                relative_target
            ],
        )

        known_good_bytes = (
            target.read_bytes()
        )

        # Simulate a bad execution.
        target.write_text(
            (
                "def add(a, b):\n"
                "    return ???\n"
            ),
            encoding="utf-8",
        )

        failing_recovery = RecoveryEngine(
            root,
            llm=FailingRepairLLM(),
            max_repair_attempts=3,
        )

        failed_report = (
            failing_recovery.recover(
                snapshot=rollback_snapshot,
                targets=[
                    relative_target
                ],
            )
        )

        assert not failed_report.success
        assert failed_report.rolled_back

        assert (
            failed_report.failure_kind
            == FailureKind.REPAIR_EXHAUSTED
        )

        assert len(
            failed_report.attempts
        ) == 3

        assert all(
            not attempt.applied
            for attempt
            in failed_report.attempts
        )

        # Most important assertion:
        # repository returns byte-for-byte to known good state.
        assert (
            target.read_bytes()
            == known_good_bytes
        )

        print("✓ Repair attempts bounded to 3")
        print("✓ Unsafe/stale repairs rejected")
        print("✓ Repair loop terminated")
        print("✓ Known-good state restored byte-for-byte")

        # ==================================================
        # TEST 6 — CREATE rollback
        # ==================================================

        print(
            "\n[6] Testing rollback of newly created files..."
        )

        created_target = (
            sandbox
            / "generated.py"
        )

        created_relative = (
            "sandbox_phase11/generated.py"
        )

        assert not created_target.exists()

        creation_snapshot = WorkspaceSnapshot(
            root,
            [
                created_relative
            ],
        )

        created_target.write_text(
            "def broken(:\n",
            encoding="utf-8",
        )

        assert created_target.exists()

        creation_snapshot.restore()

        assert not created_target.exists()

        print("✓ Missing-file state captured")
        print("✓ Failed CREATE removed during rollback")

        # ==================================================
        # TEST 7 — Validation command
        # ==================================================

        print(
            "\n[7] Testing controlled validation command..."
        )

        result = validator.validate(
            targets=[
                relative_target
            ],
            commands=[
                [
                    "python",
                    "-m",
                    "py_compile",
                    relative_target,
                ]
            ],
        )

        assert result.passed

        assert all(
            check.passed
            for check in result.checks
        )

        print("✓ Approved validation command executed")
        print("✓ Command result included in validation")

        print("\n" + "=" * 60)
        print("✓ PHASE 11 PASSED")
        print("=" * 60)

    finally:

        if sandbox.exists():
            shutil.rmtree(
                sandbox
            )


if __name__ == "__main__":
    main()