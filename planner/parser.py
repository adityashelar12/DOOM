from __future__ import annotations

import json

from pydantic import ValidationError

from parsing.json_text import extract_json_object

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
                extract_json_object(raw)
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
