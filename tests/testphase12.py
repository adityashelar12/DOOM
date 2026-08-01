from __future__ import annotations

import json
import shutil
from pathlib import Path

from planner.llm import LLMClient, LLMResponse
from planner.models import (
    ExecutionPlan,
    PlanAction,
    PlanRisk,
    PlanStep,
)

from executor.executor import Executor

from validator.models import ValidationStatus
from validator.recovery import RecoveryEngine
from validator.validator import ValidationEngine

from orchestrator.models import RunStatus
from orchestrator.orchestrator import Orchestrator
from orchestrator.report import RunReportFormatter
from orchestrator.state import (
    InvalidRunTransition,
    RunStateMachine,
)


# ============================================================
# Deterministic planner
# ============================================================

class FakePlanner:
    def plan(self, objective: str) -> ExecutionPlan:

        return ExecutionPlan(
            objective=objective,
            summary=(
                "Create a calculator, improve it, "
                "then validate it."
            ),
            steps=[
                PlanStep(
                    id=1,
                    action=PlanAction.CREATE,
                    description="Create calculator module.",
                    targets=[
                        "sandbox_phase12/calculator.py"
                    ],
                    depends_on=[],
                    risk=PlanRisk.LOW,
                    requires_confirmation=False,
                ),
                PlanStep(
                    id=2,
                    action=PlanAction.MODIFY,
                    description=(
                        "Add input validation to add()."
                    ),
                    targets=[
                        "sandbox_phase12/calculator.py"
                    ],
                    depends_on=[1],
                    risk=PlanRisk.LOW,
                    requires_confirmation=False,
                ),
            ],
            assumptions=[],
            risks=[],
        )


# ============================================================
# Deterministic execution model
# ============================================================

class FakeExecutionLLM(LLMClient):

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        if '"action": "create"' in prompt:

            action = {
                "action": "create",
                "target": "sandbox_phase12/calculator.py",
                "content": (
                    "def add(a, b):\n"
                    "    return a + b\n"
                ),
                "old": None,
                "new": None,
                "expected_occurrences": 1,
                "command": None,
                "explanation": (
                    "Create the approved calculator."
                ),
            }

        elif '"action": "modify"' in prompt:

            action = {
                "action": "patch",
                "target": "sandbox_phase12/calculator.py",
                "content": None,
                "old": (
                    "def add(a, b):\n"
                    "    return a + b"
                ),
                "new": (
                    "def add(a, b):\n"
                    "    if not isinstance(a, (int, float)) "
                    "or not isinstance(b, (int, float)):\n"
                    "        raise TypeError("
                    '"a and b must be numbers")\n'
                    "    return a + b"
                ),
                "expected_occurrences": 1,
                "command": None,
                "explanation": (
                    "Add numeric input validation."
                ),
            }

        else:
            raise AssertionError(
                "Unexpected execution-model request."
            )

        return LLMResponse(
            content=json.dumps(action),
            model="fake-phase12-executor",
        )


# ============================================================
# Recovery model
# ============================================================

class FakeRecoveryLLM(LLMClient):

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        if "failure diagnosis component" in system:

            response = {
                "failure_kind": "validation_failure",
                "summary": "Validation detected broken code.",
                "evidence": "Deterministic validation failed.",
            }

        else:

            response = {
                "target": "sandbox_phase12/calculator.py",
                "old": "THIS WILL NOT BE NEEDED",
                "new": "unused",
                "expected_occurrences": 1,
                "explanation": "Unused recovery response.",
            }

        return LLMResponse(
            content=json.dumps(response),
            model="fake-phase12-recovery",
        )


def build_orchestrator(
    root: Path,
) -> Orchestrator:

    executor = Executor(
        root,
        llm=FakeExecutionLLM(),
    )

    validator = ValidationEngine(
        root
    )

    recovery = RecoveryEngine(
        root,
        llm=FakeRecoveryLLM(),
        max_repair_attempts=3,
    )

    return Orchestrator(
        root,
        planner=FakePlanner(),
        executor=executor,
        validator=validator,
        recovery=recovery,
    )


def main() -> None:

    root = Path.cwd()

    sandbox = (
        root
        / "sandbox_phase12"
    )

    calculator = (
        sandbox
        / "calculator.py"
    )

    relative = (
        "sandbox_phase12/calculator.py"
    )

    print("=" * 60)
    print("DOOM Phase 12 — Autonomous Orchestrator Test")
    print("=" * 60)

    if sandbox.exists():
        shutil.rmtree(
            sandbox
        )

    sandbox.mkdir()

    try:

        # ==================================================
        # TEST 1 — State machine
        # ==================================================

        print(
            "\n[1] Testing run state machine..."
        )

        state = RunStateMachine()

        assert (
            state.status
            == RunStatus.CREATED
        )

        state.transition(
            RunStatus.PLANNING
        )

        state.transition(
            RunStatus.PLANNED
        )

        state.transition(
            RunStatus.SNAPSHOTTED
        )

        state.transition(
            RunStatus.EXECUTING
        )

        state.transition(
            RunStatus.VALIDATING
        )

        state.transition(
            RunStatus.COMPLETED
        )

        assert (
            state.status
            == RunStatus.COMPLETED
        )

        print("✓ Valid lifecycle accepted")

        bad_state = RunStateMachine()

        try:
            bad_state.transition(
                RunStatus.COMPLETED
            )

        except InvalidRunTransition:
            pass

        else:
            raise AssertionError(
                "Illegal state transition was accepted."
            )

        print("✓ Illegal lifecycle rejected")

        # ==================================================
        # TEST 2 — Mutation analysis
        # ==================================================

        print(
            "\n[2] Testing mutation-boundary analysis..."
        )

        plan = FakePlanner().plan(
            "Test mutation analysis."
        )

        targets = (
            Orchestrator._mutation_targets(
                plan
            )
        )

        assert targets == [
            relative
        ]

        print(
            f"Mutation targets: {len(targets)}"
        )
        print("✓ Duplicate mutation targets collapsed")

        # ==================================================
        # TEST 3 — Complete autonomous run
        # ==================================================

        print(
            "\n[3] Running complete autonomous transaction..."
        )

        orchestrator = build_orchestrator(
            root
        )

        result = orchestrator.run(
            (
                "Create a calculator and add numeric "
                "input validation."
            )
        )

        print(
            f"Run ID : {result.run_id}"
        )

        print(
            f"Status : {result.status.value.upper()}"
        )

        assert result.success

        assert (
            result.status
            == RunStatus.COMPLETED
        )

        assert result.plan is not None
        assert result.execution is not None
        assert result.validation is not None

        assert (
            result.validation.status
            == ValidationStatus.PASSED
        )

        assert result.recovery is None

        assert result.mutation_targets == [
            relative
        ]

        assert calculator.exists()

        final_content = (
            calculator.read_text(
                encoding="utf-8"
            )
        )

        assert "isinstance" in final_content
        assert "TypeError" in final_content
        assert "return a + b" in final_content

        print("✓ Objective planned")
        print("✓ Mutation boundary discovered")
        print("✓ Pre-execution snapshot created")
        print("✓ CREATE executed")
        print("✓ MODIFY executed")
        print("✓ Final source validated")
        print("✓ Transaction accepted")

        # ==================================================
        # TEST 4 — Execution failure rollback
        # ==================================================

        print(
            "\n[4] Testing atomic run rollback..."
        )

        # We need a clean pre-run state.
        shutil.rmtree(
            sandbox
        )

        sandbox.mkdir()

        assert not calculator.exists()

        class BrokenExecutionLLM(LLMClient):

            def generate(
                self,
                *,
                system: str,
                prompt: str,
            ) -> LLMResponse:

                if '"action": "create"' in prompt:

                    action = {
                        "action": "create",
                        "target": relative,
                        "content": (
                            "def add(a, b):\n"
                            "    return a + b\n"
                        ),
                        "old": None,
                        "new": None,
                        "expected_occurrences": 1,
                        "command": None,
                        "explanation": (
                            "Create calculator."
                        ),
                    }

                else:

                    # Deliberately stale patch.
                    action = {
                        "action": "patch",
                        "target": relative,
                        "content": None,
                        "old": (
                            "THIS SOURCE DOES NOT EXIST"
                        ),
                        "new": (
                            "def destroyed():\n"
                            "    pass"
                        ),
                        "expected_occurrences": 1,
                        "command": None,
                        "explanation": (
                            "Deliberately invalid patch."
                        ),
                    }

                return LLMResponse(
                    content=json.dumps(action),
                    model="broken-phase12-executor",
                )

        broken_executor = Executor(
            root,
            llm=BrokenExecutionLLM(),
        )

        broken_orchestrator = Orchestrator(
            root,
            planner=FakePlanner(),
            executor=broken_executor,
            validator=ValidationEngine(root),
            recovery=RecoveryEngine(
                root,
                llm=FakeRecoveryLLM(),
            ),
        )

        failed = broken_orchestrator.run(
            "Create and modify calculator."
        )

        assert not failed.success

        assert (
            failed.status
            == RunStatus.FAILED
        )

        # Step 1 created calculator.
        # Step 2 failed.
        # Orchestrator must restore the pre-run state,
        # meaning the newly created file disappears.
        assert not calculator.exists()

        assert failed.failure is not None

        print("✓ Partial execution detected")
        print("✓ Transaction rejected")
        print("✓ Pre-run state restored")
        print("✓ Half-applied project prevented")

        # ==================================================
        # TEST 5 — Report
        # ==================================================

        print(
            "\n[5] Testing final run report..."
        )

        report_text = (
            RunReportFormatter.format(
                result
            )
        )

        assert "DOOM Autonomous Run" in report_text
        assert "COMPLETED" in report_text
        assert result.run_id in report_text

        print("✓ Auditable run report generated")

        print("\n" + "=" * 60)
        print("✓ PHASE 12 PASSED")
        print("=" * 60)

    finally:

        if sandbox.exists():
            shutil.rmtree(
                sandbox
            )


if __name__ == "__main__":
    main()