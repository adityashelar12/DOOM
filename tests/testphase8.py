from __future__ import annotations

import json
import os
from pathlib import Path

from planner.llm import (
    LLMClient,
    LLMResponse,
    OllamaLLMClient,
)
from planner.models import PlanAction
from planner.planner import Planner
from planner.validator import (
    PlanValidationError,
    PlanValidator,
)
from planner.parser import (
    PlanParseError,
    PlanParser,
)


class FakeLLMClient(LLMClient):
    """Deterministic model used to test Planner without Ollama."""

    def generate(
        self,
        *,
        system: str,
        prompt: str,
    ) -> LLMResponse:

        plan = {
            "objective": (
                "Inspect and validate the repository indexer."
            ),
            "summary": (
                "Inspect the existing indexer and validate "
                "its current behavior without modifying files."
            ),
            "steps": [
                {
                    "id": 1,
                    "action": "inspect",
                    "description": (
                        "Inspect the repository indexer implementation."
                    ),
                    "targets": [
                        "repository/indexer.py"
                    ],
                    "depends_on": [],
                    "risk": "low",
                    "requires_confirmation": False,
                },
                {
                    "id": 2,
                    "action": "test",
                    "description": (
                        "Run the repository indexing integration test."
                    ),
                    "targets": [
                        "tests/testphase4.py"
                    ],
                    "depends_on": [1],
                    "risk": "low",
                    "requires_confirmation": False,
                },
                {
                    "id": 3,
                    "action": "validate",
                    "description": (
                        "Validate incremental indexing behavior."
                    ),
                    "targets": [],
                    "depends_on": [2],
                    "risk": "low",
                    "requires_confirmation": False,
                },
            ],
            "assumptions": [],
            "risks": [],
        }

        return LLMResponse(
            content=json.dumps(plan),
            model="fake-test-model",
        )


def main() -> None:
    root = Path.cwd()

    print("=" * 55)
    print("DOOM Phase 8 — Planner Test")
    print("=" * 55)

    # --------------------------------------------------
    # TEST 1 — Parser
    # --------------------------------------------------

    print("\n[1] Testing strict plan parser...")

    valid_json = json.dumps(
        {
            "objective": "Inspect repository indexer.",
            "summary": "Inspect existing implementation.",
            "steps": [
                {
                    "id": 1,
                    "action": "inspect",
                    "description": "Inspect indexer.",
                    "targets": [
                        "repository/indexer.py"
                    ],
                    "depends_on": [],
                    "risk": "low",
                    "requires_confirmation": False,
                }
            ],
            "assumptions": [],
            "risks": [],
        }
    )

    parsed = PlanParser.parse(valid_json)

    assert parsed.steps[0].action == PlanAction.INSPECT

    try:
        PlanParser.parse(
            "Sure! I will inspect the repository."
        )
    except PlanParseError:
        pass
    else:
        raise AssertionError(
            "Invalid model prose should be rejected."
        )

    print("✓ Strict parser working")

    # --------------------------------------------------
    # TEST 2 — Path safety
    # --------------------------------------------------

    print("\n[2] Testing workspace protection...")

    unsafe_json = json.dumps(
        {
            "objective": "Unsafe test.",
            "summary": "Attempt workspace escape.",
            "steps": [
                {
                    "id": 1,
                    "action": "modify",
                    "description": "Modify unsafe target.",
                    "targets": [
                        "../outside.py"
                    ],
                    "depends_on": [],
                    "risk": "low",
                    "requires_confirmation": False,
                },
                {
                    "id": 2,
                    "action": "test",
                    "description": "Test change.",
                    "targets": [],
                    "depends_on": [1],
                    "risk": "low",
                    "requires_confirmation": False,
                },
            ],
            "assumptions": [],
            "risks": [],
        }
    )

    unsafe_plan = PlanParser.parse(
        unsafe_json
    )

    try:
        PlanValidator(root).validate(
            unsafe_plan
        )
    except PlanValidationError:
        pass
    else:
        raise AssertionError(
            "Workspace escape should be rejected."
        )

    print("✓ Workspace escape rejected")

    # --------------------------------------------------
    # TEST 3 — Protected DOOM state
    # --------------------------------------------------

    print("\n[3] Testing protected paths...")

    protected_json = json.dumps(
        {
            "objective": "Unsafe database edit.",
            "summary": "Attempt protected state modification.",
            "steps": [
                {
                    "id": 1,
                    "action": "modify",
                    "description": "Modify DOOM database.",
                    "targets": [
                        ".doom/index.db"
                    ],
                    "depends_on": [],
                    "risk": "low",
                    "requires_confirmation": False,
                },
                {
                    "id": 2,
                    "action": "validate",
                    "description": "Validate.",
                    "targets": [],
                    "depends_on": [1],
                    "risk": "low",
                    "requires_confirmation": False,
                },
            ],
            "assumptions": [],
            "risks": [],
        }
    )

    protected_plan = PlanParser.parse(
        protected_json
    )

    try:
        PlanValidator(root).validate(
            protected_plan
        )
    except PlanValidationError:
        pass
    else:
        raise AssertionError(
            ".doom should be protected."
        )

    print("✓ Internal DOOM state protected")

    # --------------------------------------------------
    # TEST 4 — Fake LLM full pipeline
    # --------------------------------------------------

    print("\n[4] Testing planner with deterministic LLM...")

    planner = Planner(
        root,
        llm=FakeLLMClient(),
        context_tokens=4000,
    )

    result = planner.plan(
        "Inspect RepositoryIndexer and verify "
        "incremental indexing behavior."
    )

    assert result.model == "fake-test-model"
    assert result.plan.steps
    assert result.context_tokens <= 4000

    print(f"Model          : {result.model}")
    print(f"Context tokens : {result.context_tokens}")
    print(f"Plan steps     : {len(result.plan.steps)}")

    for step in result.plan.steps:
        print(
            f"  {step.id}. "
            f"{step.action.value.upper()} "
            f"→ {step.description}"
        )

    print("✓ Planner architecture works independently of Qwen")

    # --------------------------------------------------
    # TEST 5 — Dependency validation
    # --------------------------------------------------

    print("\n[5] Testing dependency protection...")

    broken_json = json.dumps(
        {
            "objective": "Broken dependency.",
            "summary": "Invalid plan dependency.",
            "steps": [
                {
                    "id": 1,
                    "action": "inspect",
                    "description": "Inspect.",
                    "targets": [
                        "repository/indexer.py"
                    ],
                    "depends_on": [2],
                    "risk": "low",
                    "requires_confirmation": False,
                },
                {
                    "id": 2,
                    "action": "validate",
                    "description": "Validate.",
                    "targets": [],
                    "depends_on": [],
                    "risk": "low",
                    "requires_confirmation": False,
                },
            ],
            "assumptions": [],
            "risks": [],
        }
    )

    broken_plan = PlanParser.parse(
        broken_json
    )

    try:
        PlanValidator(root).validate(
            broken_plan
        )
    except PlanValidationError:
        pass
    else:
        raise AssertionError(
            "Forward dependency should be rejected."
        )

    print("✓ Invalid dependencies rejected")

    # --------------------------------------------------
    # TEST 6 — Recorded model output drift
    #
    # Every shape below was produced by a real model.
    # Replaying them keeps the normalizer honest without
    # making the phase depend on a running Ollama.
    # --------------------------------------------------

    print("\n[6] Testing recorded model drift...")

    drifted = (
        "Here is the plan:\n"
        "```json\n"
        "{\n"
        '  "objective": "Improve indexer efficiency",\n'
        '  "summary": "Reduce redundant filesystem reads.",\n'
        '  "notes": "commentary the schema forbids",\n'
        '  "steps": [\n'
        '    {"id": "1", "action": "INSPECT",\n'
        '     "description": "Read the indexer {and its helpers}",\n'
        '     "targets": "repository/indexer.py",\n'
        '     "depends_on": [], "risk": "Low"},\n'
        '    {"id": 2, "action": " modify ",\n'
        '     "description": "Cache repeated stat calls",\n'
        '     "targets": ["repository/indexer.py"],\n'
        '     "depends_on": ["1"], "commentary": "extra key"}\n'
        "  ],\n"
        '  "assumptions": "a bare string, not a list",\n'
        '  "risks": [\n'
        '    {"id": 1, "description": "May change behavior",\n'
        '     "risk": "medium"},\n'
        '    {"id": 2, "description": "May affect results",\n'
        '     "risk": "medium"}\n'
        "  ]\n"
        "}\n"
        "```\n"
        "Hope that helps!"
    )

    recovered = PlanParser.parse(drifted)

    # Prose and code fences stripped.
    assert (
        recovered.objective
        == "Improve indexer efficiency"
    )

    # Objects rendered as strings (the original failure).
    assert recovered.risks == [
        "May change behavior",
        "May affect results",
    ]

    # Bare string promoted to a list.
    assert recovered.assumptions == [
        "a bare string, not a list"
    ]

    # Enum casing and padding normalized.
    assert (
        recovered.steps[0].action
        == PlanAction.INSPECT
    )
    assert (
        recovered.steps[1].action
        == PlanAction.MODIFY
    )

    # Scalars widened, numeric strings converted.
    assert recovered.steps[0].id == 1
    assert recovered.steps[0].targets == [
        "repository/indexer.py"
    ]
    assert recovered.steps[1].depends_on == [1]

    # Braces inside a description did not truncate the scan.
    assert (
        "{and its helpers}"
        in recovered.steps[0].description
    )

    print("✓ Fenced output recovered")
    print("✓ Object risks coerced to strings")
    print("✓ Forbidden extra keys dropped")
    print("✓ Enum casing and scalars normalized")

    # ----------------------------------------------
    # Padded empty step.
    #
    # qwen3 repeatedly appends a step it never filled.
    # An empty record carries no intent, so it is dropped;
    # a step missing only its action still fails.
    # ----------------------------------------------

    padded = PlanParser.parse(
        json.dumps(
            {
                "objective": "o",
                "summary": "s",
                "steps": [
                    {
                        "id": 1,
                        "action": "modify",
                        "description": "Edit it",
                        "targets": ["f.py"],
                    },
                    {
                        "id": 2,
                        "action": None,
                        "description": None,
                        "targets": [],
                    },
                ],
            }
        )
    )

    assert len(padded.steps) == 1
    assert padded.steps[0].id == 1

    try:
        PlanParser.parse(
            json.dumps(
                {
                    "objective": "o",
                    "summary": "s",
                    "steps": [
                        {
                            "id": 1,
                            "action": None,
                            "description": (
                                "real intent, no action"
                            ),
                            "targets": ["f.py"],
                        }
                    ],
                }
            )
        )
    except PlanParseError:
        pass
    else:
        raise AssertionError(
            "A step with intent but no action must fail."
        )

    print("✓ Padded empty steps dropped")
    print("✓ Half-filled steps still rejected")

    # Normalization must not weaken validation.
    for name, invalid in (
        (
            "create without targets",
            {
                "objective": "o",
                "summary": "s",
                "steps": [
                    {
                        "id": 1,
                        "action": "create",
                        "description": "d",
                        "targets": [],
                    }
                ],
            },
        ),
        (
            "unknown action verb",
            {
                "objective": "o",
                "summary": "s",
                "steps": [
                    {
                        "id": 1,
                        "action": "refactor",
                        "description": "d",
                        "targets": ["f.py"],
                    }
                ],
            },
        ),
        (
            "no steps",
            {
                "objective": "o",
                "summary": "s",
                "steps": [],
            },
        ),
    ):
        try:
            PlanParser.parse(
                json.dumps(invalid)
            )
        except PlanParseError:
            pass
        else:
            raise AssertionError(
                f"Normalizer weakened validation: {name}"
            )

    print("✓ Invalid plans still rejected")

    # --------------------------------------------------
    # TEST 7 — Live model (opt-in)
    #
    # Excluded from the deterministic suite. Enable with:
    #   DOOM_LIVE_MODEL=1 python tests/testphase8.py
    # --------------------------------------------------

    if not os.environ.get("DOOM_LIVE_MODEL"):

        print(
            "\n[7] Live model smoke test skipped "
            "(set DOOM_LIVE_MODEL=1 to enable)."
        )

        print("\n" + "=" * 55)
        print("✓ PHASE 8 PASSED")
        print("=" * 55)

        return

    print("\n[7] Testing real Qwen planner...")
    print("This may load qwen3 into memory.")

    real_planner = Planner(
        root,
        llm=OllamaLLMClient(
            model="qwen3:latest"
        ),
        context_tokens=4000,
    )

    real_result = real_planner.plan(
        (
            "Inspect repository/indexer.py and propose "
            "a safe plan to improve its efficiency "
            "without changing behavior."
        )
    )

    assert real_result.plan.steps
    assert real_result.context_tokens <= 4000

    # A budget ceiling alone passes trivially at zero, which is
    # what an empty knowledge graph produces. Assert a floor so
    # planning-without-context fails loudly instead of silently
    # returning a paraphrase of the objective.
    assert real_result.context_tokens > 0, (
        "Planner received no repository context. "
        "Build the knowledge graph first: doom index"
    )

    print(f"\nModel          : {real_result.model}")
    print(
        f"Context tokens : "
        f"{real_result.context_tokens}"
    )
    print(
        f"Objective      : "
        f"{real_result.plan.objective}"
    )

    print("\nQwen plan:")

    for step in real_result.plan.steps:
        targets = (
            ", ".join(step.targets)
            if step.targets
            else "-"
        )

        print(
            f"  {step.id}. "
            f"{step.action.value.upper()}\n"
            f"     {step.description}\n"
            f"     targets: {targets}\n"
            f"     risk: {step.risk.value}"
        )

    print("✓ Real Qwen produced a validated plan")

    print("\n" + "=" * 55)
    print("✓ PHASE 8 PASSED")
    print("=" * 55)


if __name__ == "__main__":
    main()