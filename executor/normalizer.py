from __future__ import annotations

from typing import Any

from executor.models import ExecutionAction


class ActionNormalizer:
    """
    Repairs structurally valid but schema-divergent actions.

    The planner has an equivalent stage. The executor needs its
    own because it is the second place model output enters the
    system, and an unrepaired action fails the step, rolls the
    workspace back and aborts the run.

    Fully deterministic. No model is consulted.
    """

    # DOOM uses two vocabularies for the same operation: plan
    # steps say "modify", executor actions say "patch". The
    # executor prompt embeds the plan step directly above the
    # action schema, so a model routinely echoes the plan verb.
    #
    # Only unambiguous correspondences appear here, derived from
    # ExecutionPolicy.ACTION_MAP. "validate" is deliberately
    # absent: it permits read, command or none, and choosing
    # between them would be guessing rather than translating.
    #
    # A translated action is still checked against the approved
    # step by ExecutionPolicy, so a wrong mapping is caught
    # rather than executed.
    PLAN_VERBS = {
        "inspect": "read",
        "modify": "patch",
        "test": "command",
    }

    @staticmethod
    def normalize(
        data: dict[str, Any],
    ) -> dict[str, Any]:

        action = ActionNormalizer._known_keys(
            data
        )

        action["action"] = ActionNormalizer._as_action(
            action.get("action")
        )

        action["target"] = ActionNormalizer._as_optional_text(
            action.get("target")
        )

        action["command"] = ActionNormalizer._as_command(
            action.get("command")
        )

        if not action.get("explanation"):
            # Required by the schema but carries no safety
            # weight, so a missing one should not fail a step
            # that is otherwise exact.
            action["explanation"] = (
                "No explanation supplied."
            )

        return action

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------

    @staticmethod
    def _known_keys(
        data: dict[str, Any],
    ) -> dict[str, Any]:

        allowed = set(
            ExecutionAction.model_fields.keys()
        )

        return {
            key: value
            for key, value in data.items()
            if key in allowed
        }

    @staticmethod
    def _as_action(
        value: Any,
    ) -> Any:

        if not isinstance(value, str):
            return value

        cleaned = value.strip().lower()

        return ActionNormalizer.PLAN_VERBS.get(
            cleaned,
            cleaned,
        )

    @staticmethod
    def _as_optional_text(
        value: Any,
    ) -> Any:
        """Treat an empty target as absent rather than as ''."""

        if isinstance(value, str) and not value.strip():
            return None

        return value

    @staticmethod
    def _as_command(
        value: Any,
    ) -> Any:
        """
        Accept a command given as a bare string.

        Never split on whitespace. Splitting invents an argument
        vector the model did not write, and the command boundary
        is a security control. A single token is a complete
        argument list; anything longer stays as-is and fails
        schema validation.
        """

        if value is None:
            return None

        if isinstance(value, str):

            stripped = value.strip()

            if not stripped:
                return None

            if " " in stripped:
                return value

            return [stripped]

        return value
