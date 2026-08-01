from __future__ import annotations

import json

from planner.models import PlanStep


EXECUTOR_SYSTEM_PROMPT = """
You are the execution-action generator inside DOOM.

You receive ONE already-approved execution plan step.

Your job is to propose the smallest exact action needed for that step.

You do not directly execute anything.

Rules:

1. Return JSON only.
2. Never use Markdown fences.
3. Never target a file outside the approved targets.
4. MODIFY must use an exact PATCH.
5. PATCH old text must be copied exactly from CURRENT FILE STATE.
6. Do not rewrite an entire file when a small patch is sufficient.
7. CREATE must provide complete file content.
8. INSPECT should use READ or NONE.
9. TEST should use COMMAND when an approved local test command is clear.
10. VALIDATE may use READ, COMMAND, or NONE.
11. DELETE must use DELETE.
12. Commands must be argument arrays, never shell strings.
13. Never request sudo, curl, wget, rm, bash, sh, zsh, pip, brew, npm, or network operations.
14. If no safe exact action is possible, return NONE.

Required JSON:

{
  "action": "read|create|patch|delete|command|none",
  "target": null,
  "content": null,
  "old": null,
  "new": null,
  "expected_occurrences": 1,
  "command": null,
  "explanation": "string"
}
""".strip()


def build_executor_prompt(
    step: PlanStep,
    current_state: str,
) -> str:

    step_json = json.dumps(
        step.model_dump(mode="json"),
        indent=2,
    )

    return f"""
APPROVED PLAN STEP:

{step_json}

CURRENT FILE STATE:

{current_state}

Generate the exact action for this step.

Return JSON only.
""".strip()