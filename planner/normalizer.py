from __future__ import annotations

import json
from typing import Any

from planner.models import ExecutionPlan, PlanStep


class PlanNormalizer:
    """
    Repairs structurally valid but schema-divergent model output.

    Different models describe the same plan in different shapes.
    One returns risks as strings, another as objects. One writes
    "CREATE", another writes "create". One adds a commentary key
    the schema forbids.

    None of those are planning errors, so none of them should
    fail a plan. This stage absorbs shape drift so that schema
    validation only ever rejects genuinely invalid plans.

    Fully deterministic. No model is consulted.
    """

    # Keys searched, in order, when an object appears where a
    # plain string was expected.
    DESCRIPTIVE_KEYS = (
        "description",
        "text",
        "summary",
        "detail",
        "message",
        "name",
        "title",
        "risk",
        "assumption",
    )

    # --------------------------------------------------
    # Entry point
    # --------------------------------------------------

    @staticmethod
    def normalize(
        data: dict[str, Any],
    ) -> dict[str, Any]:

        plan = PlanNormalizer._known_keys(
            data,
            ExecutionPlan,
        )

        plan["objective"] = PlanNormalizer._as_string(
            plan.get("objective")
        )

        plan["summary"] = PlanNormalizer._as_string(
            plan.get("summary")
        )

        plan["assumptions"] = PlanNormalizer._as_string_list(
            plan.get("assumptions")
        )

        plan["risks"] = PlanNormalizer._as_string_list(
            plan.get("risks")
        )

        steps = plan.get("steps")

        if isinstance(steps, dict):
            steps = [steps]

        if not isinstance(steps, list):
            steps = []

        usable = [
            step
            for step in steps
            if isinstance(step, dict)
            and not PlanNormalizer._is_empty_step(step)
        ]

        plan["steps"] = [
            PlanNormalizer._normalize_step(
                step,
                position,
            )
            for position, step in enumerate(
                usable,
                start=1,
            )
        ]

        return plan

    @staticmethod
    def _is_empty_step(
        data: dict[str, Any],
    ) -> bool:
        """
        Detect a step that carries no intent whatsoever.

        Models occasionally pad the step array with a slot they
        never filled — no action, no description, no targets.
        Discarding an empty record is not the same as guessing
        what a partially filled step meant, so this stays
        within the rule that normalization reshapes intent but
        never invents it. A step missing only its action still
        fails validation, loudly.

        Dropping a trailing empty step keeps ids contiguous. If
        one appears mid-plan the resulting gap is rejected by
        PlanValidator rather than silently renumbered.
        """

        for key in (
            "action",
            "description",
            "targets",
        ):
            value = data.get(key)

            if value is None:
                continue

            if isinstance(value, str):
                if value.strip():
                    return False
                continue

            if isinstance(value, (list, tuple, dict)):
                if len(value) > 0:
                    return False
                continue

            return False

        return True

    # --------------------------------------------------
    # Steps
    # --------------------------------------------------

    @staticmethod
    def _normalize_step(
        data: dict[str, Any],
        position: int,
    ) -> dict[str, Any]:

        step = PlanNormalizer._known_keys(
            data,
            PlanStep,
        )

        step["id"] = PlanNormalizer._as_int(
            step.get("id"),
            default=position,
        )

        step["action"] = PlanNormalizer._as_enum(
            step.get("action")
        )

        step["description"] = PlanNormalizer._as_string(
            step.get("description")
        )

        step["targets"] = PlanNormalizer._as_string_list(
            step.get("targets")
        )

        step["depends_on"] = PlanNormalizer._as_int_list(
            step.get("depends_on")
        )

        if "risk" in step:
            step["risk"] = PlanNormalizer._as_enum(
                step.get("risk")
            )

        return step

    # --------------------------------------------------
    # Coercion helpers
    # --------------------------------------------------

    @staticmethod
    def _known_keys(
        data: dict[str, Any],
        model: type,
    ) -> dict[str, Any]:
        """
        Drop keys the schema forbids.

        Derived from the model itself so the normalizer cannot
        drift out of sync with the schema it feeds.
        """

        allowed = set(
            model.model_fields.keys()
        )

        return {
            key: value
            for key, value in data.items()
            if key in allowed
        }

    @staticmethod
    def _as_string(
        value: Any,
    ) -> Any:
        """Render scalars and objects as plain text."""

        if value is None or isinstance(value, str):
            return value

        if isinstance(value, (int, float, bool)):
            return str(value)

        if isinstance(value, dict):

            for key in PlanNormalizer.DESCRIPTIVE_KEYS:

                candidate = value.get(key)

                if (
                    isinstance(candidate, str)
                    and candidate.strip()
                ):
                    return candidate.strip()

            return json.dumps(
                value,
                sort_keys=True,
                separators=(", ", ": "),
            )

        if isinstance(value, list):
            return " ".join(
                str(
                    PlanNormalizer._as_string(item)
                )
                for item in value
            )

        return value

    @staticmethod
    def _as_string_list(
        value: Any,
    ) -> Any:

        if value is None:
            return []

        if isinstance(value, str):
            return (
                [value]
                if value.strip()
                else []
            )

        if isinstance(value, dict):
            value = [value]

        if not isinstance(value, list):
            return value

        normalized: list[Any] = []

        for item in value:

            rendered = PlanNormalizer._as_string(
                item
            )

            if (
                isinstance(rendered, str)
                and rendered.strip()
            ):
                normalized.append(
                    rendered.strip()
                )

        return normalized

    @staticmethod
    def _as_int(
        value: Any,
        *,
        default: int,
    ) -> Any:

        if isinstance(value, bool):
            return default

        if isinstance(value, int):
            return value

        if isinstance(value, str):

            stripped = value.strip()

            if stripped.isdigit():
                return int(stripped)

        if value is None:
            return default

        return value

    @staticmethod
    def _as_int_list(
        value: Any,
    ) -> Any:

        if value is None:
            return []

        if isinstance(value, bool):
            return []

        if isinstance(value, int):
            return [value]

        if isinstance(value, str):
            value = [value]

        if not isinstance(value, list):
            return value

        normalized: list[Any] = []

        for item in value:

            if isinstance(item, dict):
                item = (
                    item.get("id")
                    or item.get("step")
                )

            converted = PlanNormalizer._as_int(
                item,
                default=0,
            )

            if (
                isinstance(converted, int)
                and converted > 0
            ):
                normalized.append(converted)

        return normalized

    @staticmethod
    def _as_enum(
        value: Any,
    ) -> Any:
        """Normalize enum casing and surrounding whitespace."""

        if isinstance(value, str):
            return value.strip().lower()

        return value
