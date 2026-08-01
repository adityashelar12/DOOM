from __future__ import annotations

import json

from pydantic import ValidationError

from executor.models import ExecutionAction
from executor.normalizer import ActionNormalizer
from parsing.json_text import extract_json_object


class ActionParseError(ValueError):
    """Model output could not become a trusted execution action."""


class ActionParser:
    @staticmethod
    def parse(
        raw: str,
    ) -> ExecutionAction:

        raw = raw.strip()

        if not raw:
            raise ActionParseError(
                "Executor returned empty output."
            )

        try:
            data = json.loads(
                extract_json_object(raw)
            )

        except json.JSONDecodeError as exc:
            raise ActionParseError(
                "Executor output is not valid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ActionParseError(
                "Executor output must be a JSON object."
            )

        data = ActionNormalizer.normalize(data)

        try:
            return ExecutionAction.model_validate(
                data
            )

        except ValidationError as exc:
            raise ActionParseError(
                f"Executor action failed schema "
                f"validation: {exc}"
            ) from exc