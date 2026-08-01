from __future__ import annotations

from planner.models import PlanAction, PlanStep

from executor.models import (
    ActionType,
    ExecutionAction,
)


class ExecutionPolicyError(PermissionError):
    """Execution action violated the approved plan."""


class ExecutionPolicy:
    """Ensures model-generated actions match approved plan steps."""

    ACTION_MAP = {
        PlanAction.INSPECT: {
            ActionType.READ,
            ActionType.NONE,
        },
        PlanAction.CREATE: {
            ActionType.CREATE,
        },
        PlanAction.MODIFY: {
            ActionType.PATCH,
        },
        PlanAction.DELETE: {
            ActionType.DELETE,
        },
        PlanAction.TEST: {
            ActionType.COMMAND,
            ActionType.NONE,
        },
        PlanAction.VALIDATE: {
            ActionType.READ,
            ActionType.COMMAND,
            ActionType.NONE,
        },
    }

    def validate(
        self,
        step: PlanStep,
        action: ExecutionAction,
    ) -> ExecutionAction:

        allowed = self.ACTION_MAP[
            step.action
        ]

        if action.action not in allowed:
            raise ExecutionPolicyError(
                f"{step.action.value} step cannot request "
                f"{action.action.value}."
            )

        if action.action in {
            ActionType.READ,
            ActionType.CREATE,
            ActionType.PATCH,
            ActionType.DELETE,
        }:
            if not action.target:
                raise ExecutionPolicyError(
                    "Filesystem action requires target."
                )

            if (
                step.targets
                and action.target not in step.targets
            ):
                raise ExecutionPolicyError(
                    f"Action target was not approved by plan: "
                    f"{action.target}"
                )

        if action.action == ActionType.CREATE:
            if action.content is None:
                raise ExecutionPolicyError(
                    "CREATE requires content."
                )

        if action.action == ActionType.PATCH:
            if action.old is None or action.new is None:
                raise ExecutionPolicyError(
                    "PATCH requires old and new text."
                )

            if not action.old:
                raise ExecutionPolicyError(
                    "PATCH old text cannot be empty."
                )

        if action.action == ActionType.COMMAND:
            if not action.command:
                raise ExecutionPolicyError(
                    "COMMAND requires argument list."
                )

        return action