from __future__ import annotations

import json

from pydantic import ValidationError

from planner.models import ExecutionPlan
from planner.normalizer import PlanNormalizer


class PlanParseError(ValueError):
    """Raised when model output cannot become a valid plan."""


class PlanParser:
    """
    Converts untrusted model output into typed plan data.

    The pipeline is deliberately staged:

        raw text
          -> JSON extraction
          -> normalization
          -> schema validation

    Extraction and normalization absorb the ways models differ
    from each other. Validation then rejects only plans that are
    genuinely invalid, not plans that were merely phrased
    differently.
    """

    @staticmethod
    def parse(
        raw: str,
    ) -> ExecutionPlan:

        raw = raw.strip()

        if not raw:
            raise PlanParseError(
                "Planner returned empty output."
            )

        try:
            data = json.loads(
                PlanParser._extract_json_object(raw)
            )

        except json.JSONDecodeError as exc:
            raise PlanParseError(
                "Planner output is not valid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise PlanParseError(
                "Planner output must be a JSON object."
            )

        data = PlanNormalizer.normalize(data)

        try:
            return ExecutionPlan.model_validate(
                data
            )

        except ValidationError as exc:
            raise PlanParseError(
                f"Planner output failed schema validation: {exc}"
            ) from exc

    @staticmethod
    def _extract_json_object(
        raw: str,
    ) -> str:
        """
        Recover the JSON object from surrounding text.

        Ollama honours format="json", but reasoning models and
        other providers routinely wrap output in fences or
        commentary. Scanning for the first balanced object keeps
        the parser provider-independent.

        String literals are tracked so that braces inside plan
        descriptions never terminate the scan early.
        """

        start = raw.find("{")

        if start == -1:
            return raw

        depth = 0
        in_string = False
        escaped = False

        for position in range(
            start,
            len(raw),
        ):
            character = raw[position]

            if in_string:

                if escaped:
                    escaped = False

                elif character == "\\":
                    escaped = True

                elif character == '"':
                    in_string = False

                continue

            if character == '"':
                in_string = True

            elif character == "{":
                depth += 1

            elif character == "}":
                depth -= 1

                if depth == 0:
                    return raw[
                        start:position + 1
                    ]

        return raw[start:]