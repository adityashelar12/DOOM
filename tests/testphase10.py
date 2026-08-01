from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from planner.llm import (
    LLMClient,
    LLMResponse,
    OllamaLLMClient,
)
from planner.models import (
    ExecutionPlan,
    PlanAction,
    PlanRisk,
    PlanStep,
)

from executor.command import (
    CommandExecutor,
    CommandPolicyError,
)
from executor.executor import Executor
from executor.models import ExecutionStatus


# ============================================================
# Deterministic execution model
# ============================================================

class FakeExecutionLLM(LLMClient):
    """
    Returns deterministic actions based on the approved
    plan step contained in the executor prompt.
    """

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        # CREATE
        if '"action": "create"' in prompt:

            action = {
                "action": "create",
                "target": "sandbox_phase10/calculator.py",
                "content": (
                    "def add(a, b):\n"
                    "    return a + b\n"
                ),
                "old": None,
                "new": None,
                "expected_occurrences": 1,
                "command": None,
                "explanation": (
                    "Create the approved calculator module."
                ),
            }

        # MODIFY
        elif '"action": "modify"' in prompt:

            action = {
                "action": "patch",
                "target": "sandbox_phase10/calculator.py",
                "content": None,
                "old": (
                    "def add(a, b):\n"
                    "    return a + b"
                ),
                "new": (
                    "def add(a, b):\n"
                    '    """Return the sum of two values."""\n'
                    "    return a + b"
                ),
                "expected_occurrences": 1,
                "command": None,
                "explanation": (
                    "Add documentation without changing behavior."
                ),
            }

        # TEST
        elif '"action": "test"' in prompt:

            action = {
                "action": "command",
                "target": None,
                "content": None,
                "old": None,
                "new": None,
                "expected_occurrences": 1,
                "command": [
                    "python",
                    "-m",
                    "tests.phase10_sandbox_test",
                ],
                "explanation": (
                    "Run the approved Phase 10 sandbox test."
                ),
            }

        # VALIDATE / fallback
        else:

            action = {
                "action": "read",
                "target": "sandbox_phase10/calculator.py",
                "content": None,
                "old": None,
                "new": None,
                "expected_occurrences": 1,
                "command": None,
                "explanation": (
                    "Read the final file for validation."
                ),
            }

        return LLMResponse(
            content=json.dumps(action),
            model="fake-execution-model",
        )


def deterministic_plan() -> ExecutionPlan:

    return ExecutionPlan(
        objective=(
            "Create, document and verify a small "
            "calculator module."
        ),
        summary=(
            "Exercise the complete controlled "
            "execution pipeline."
        ),
        steps=[
            PlanStep(
                id=1,
                action=PlanAction.CREATE,
                description=(
                    "Create a small calculator module."
                ),
                targets=[
                    "sandbox_phase10/calculator.py"
                ],
                depends_on=[],
                risk=PlanRisk.LOW,
                requires_confirmation=False,
            ),
            PlanStep(
                id=2,
                action=PlanAction.MODIFY,
                description=(
                    "Add documentation to the add function "
                    "without changing behavior."
                ),
                targets=[
                    "sandbox_phase10/calculator.py"
                ],
                depends_on=[1],
                risk=PlanRisk.LOW,
                requires_confirmation=False,
            ),
            PlanStep(
                id=3,
                action=PlanAction.TEST,
                description=(
                    "Run the sandbox calculator test."
                ),
                targets=[],
                depends_on=[2],
                risk=PlanRisk.LOW,
                requires_confirmation=False,
            ),
            PlanStep(
                id=4,
                action=PlanAction.VALIDATE,
                description=(
                    "Inspect the final calculator module."
                ),
                targets=[
                    "sandbox_phase10/calculator.py"
                ],
                depends_on=[3],
                risk=PlanRisk.LOW,
                requires_confirmation=False,
            ),
        ],
        assumptions=[],
        risks=[],
    )


def main() -> None:

    root = Path.cwd()

    sandbox = root / "sandbox_phase10"

    sandbox_test = (
        root
        / "tests"
        / "phase10_sandbox_test.py"
    )

    print("=" * 60)
    print("DOOM Phase 10 — Executor Test")
    print("=" * 60)

    # --------------------------------------------------
    # Cleanup previous interrupted run
    # --------------------------------------------------

    if sandbox.exists():
        shutil.rmtree(sandbox)

    sandbox.mkdir()

    sandbox_test.write_text(
        (
            "from sandbox_phase10.calculator import add\n\n"
            "\n"
            "def test_add():\n"
            "    assert add(2, 3) == 5\n"
            "\n"
            "\n"
            "if __name__ == '__main__':\n"
            "    test_add()\n"
        ),
        encoding="utf-8",
    )

    try:

        # ==================================================
        # TEST 1 — Command policy
        # ==================================================

        print("\n[1] Testing command boundary...")

        commands = CommandExecutor(root)

        try:
            commands.run(
                [
                    "bash",
                    "-c",
                    "echo unsafe",
                ]
            )

        except CommandPolicyError:
            pass

        else:
            raise AssertionError(
                "bash execution should be denied."
            )

        try:
            commands.run(
                [
                    "python",
                    "-c",
                    "print('unsafe')",
                ]
            )

        except CommandPolicyError:
            pass

        else:
            raise AssertionError(
                "python -c should be denied."
            )

        print("✓ Arbitrary shell denied")
        print("✓ Python inline execution denied")

        # ==================================================
        # TEST 2 — Deterministic executor
        # ==================================================

        print(
            "\n[2] Running deterministic execution pipeline..."
        )

        executor = Executor(
            root,
            llm=FakeExecutionLLM(),
        )

        report = executor.execute(
            deterministic_plan()
        )

        for result in report.results:

            print(
                f"  Step {result.step_id}: "
                f"{result.status.value.upper()} "
                f"{result.action.value.upper()}"
            )

            if result.diff:
                print("    diff generated")

            if result.output:
                print("    output captured")

        assert report.success

        assert len(report.results) == 4

        assert all(
            result.status
            == ExecutionStatus.SUCCESS
            for result in report.results
        )

        calculator = (
            sandbox
            / "calculator.py"
        )

        assert calculator.exists()

        content = calculator.read_text(
            encoding="utf-8"
        )

        assert (
            '"""Return the sum of two values."""'
            in content
        )

        print("✓ CREATE executed")
        print("✓ PATCH executed")
        print("✓ TEST executed")
        print("✓ VALIDATE executed")
        print("✓ Dependency chain respected")

        # ==================================================
        # TEST 3 — Failed dependency protection
        # ==================================================

        print(
            "\n[3] Testing dependency failure handling..."
        )

        broken_plan = ExecutionPlan(
            objective="Test dependency protection.",
            summary="Create should fail.",
            steps=[
                PlanStep(
                    id=1,
                    action=PlanAction.CREATE,
                    description=(
                        "Attempt to create existing file."
                    ),
                    targets=[
                        "sandbox_phase10/calculator.py"
                    ],
                    depends_on=[],
                    risk=PlanRisk.LOW,
                    requires_confirmation=False,
                ),
                PlanStep(
                    id=2,
                    action=PlanAction.MODIFY,
                    description=(
                        "This step must never execute."
                    ),
                    targets=[
                        "sandbox_phase10/calculator.py"
                    ],
                    depends_on=[1],
                    risk=PlanRisk.LOW,
                    requires_confirmation=False,
                ),
            ],
            assumptions=[],
            risks=[],
        )

        broken_report = executor.execute(
            broken_plan
        )

        assert (
            broken_report.results[0].status
            == ExecutionStatus.FAILED
        )

        assert (
            broken_report.results[1].status
            == ExecutionStatus.SKIPPED
        )

        print("✓ Failed step detected")
        print("✓ Dependent step skipped")

        # ==================================================
        # TEST 4 — Confirmation gate
        # ==================================================

        print(
            "\n[4] Testing confirmation boundary..."
        )

        delete_plan = ExecutionPlan(
            objective="Delete disposable calculator.",
            summary="Test confirmation gate.",
            steps=[
                PlanStep(
                    id=1,
                    action=PlanAction.DELETE,
                    description=(
                        "Delete the disposable calculator."
                    ),
                    targets=[
                        "sandbox_phase10/calculator.py"
                    ],
                    depends_on=[],
                    risk=PlanRisk.HIGH,
                    requires_confirmation=True,
                ),
            ],
            assumptions=[],
            risks=[],
        )

        denied_report = executor.execute(
            delete_plan
        )

        assert (
            denied_report.results[0].status
            == ExecutionStatus.DENIED
        )

        assert calculator.exists()

        print("✓ Unconfirmed destructive step denied")

        # We deliberately DO NOT confirm it here.
        # Cleanup remains outside the agent.

        # ==================================================
        # TEST 5 — Real Qwen patch (opt-in)
        #
        # Excluded from the deterministic suite. Enable with:
        #   DOOM_LIVE_MODEL=1 python tests/testphase10.py
        # ==================================================

        if not os.environ.get("DOOM_LIVE_MODEL"):

            print(
                "\n[5] Live model execution skipped "
                "(set DOOM_LIVE_MODEL=1 to enable)."
            )

            print("\n" + "=" * 60)
            print("✓ PHASE 10 PASSED")
            print("=" * 60)

            return

        print(
            "\n[5] Testing real Qwen controlled execution..."
        )

        print(
            "Qwen may load into memory."
        )

        qwen_target = (
            sandbox
            / "qwen_example.py"
        )

        qwen_target.write_text(
            (
                "def multiply(a, b):\n"
                "    return a * b\n"
            ),
            encoding="utf-8",
        )

        real_plan = ExecutionPlan(
            objective=(
                "Add a concise docstring to the multiply "
                "function without changing behavior."
            ),
            summary=(
                "Apply one small documentation-only patch."
            ),
            steps=[
                PlanStep(
                    id=1,
                    action=PlanAction.MODIFY,
                    description=(
                        "Add a concise Python docstring to "
                        "multiply without changing its logic."
                    ),
                    targets=[
                        "sandbox_phase10/qwen_example.py"
                    ],
                    depends_on=[],
                    risk=PlanRisk.LOW,
                    requires_confirmation=False,
                ),
            ],
            assumptions=[],
            risks=[],
        )

        real_executor = Executor(
            root,
            llm=OllamaLLMClient(
                model="qwen3:latest"
            ),
        )

        real_report = real_executor.execute(
            real_plan
        )

        result = real_report.results[0]

        print(
            f"Qwen result: "
            f"{result.status.value.upper()}"
        )

        print(
            f"Action: "
            f"{result.action.value.upper()}"
        )

        if result.message:
            print(
                f"Message: {result.message}"
            )

        if result.diff:
            print("\nGenerated diff:")
            print(result.diff)

        assert result.status == ExecutionStatus.SUCCESS

        final_qwen_content = (
            qwen_target.read_text(
                encoding="utf-8"
            )
        )

        assert "def multiply" in final_qwen_content
        assert "return a * b" in final_qwen_content

        # Behavior must remain unchanged.
        assert final_qwen_content != (
            "def multiply(a, b):\n"
            "    return a * b\n"
        )

        print("✓ Qwen generated exact patch")
        print("✓ Policy approved patch")
        print("✓ Tool layer applied patch")
        print("✓ Original function logic preserved")

        print("\n" + "=" * 60)
        print("✓ PHASE 10 PASSED")
        print("=" * 60)

    finally:

        if sandbox.exists():
            shutil.rmtree(
                sandbox
            )

        sandbox_test.unlink(
            missing_ok=True
        )


if __name__ == "__main__":
    main()