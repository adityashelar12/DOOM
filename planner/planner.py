from __future__ import annotations

from pathlib import Path

from context.assembler import ContextAssembler
from context.formatter import ContextFormatter

from planner.llm import (
    LLMClient,
    OllamaLLMClient,
)
from planner.models import PlannerResult
from planner.parser import PlanParser
from planner.prompts import (
    PLANNER_SYSTEM_PROMPT,
    build_planner_prompt,
)
from planner.validator import PlanValidator


class Planner:
    """Creates validated execution plans from user tasks."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        llm: LLMClient | None = None,
        context_tokens: int = 12_000,
    ) -> None:

        self.root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        if not self.root.is_dir():
            raise NotADirectoryError(
                f"Workspace does not exist: {self.root}"
            )

        self.llm = (
            llm
            if llm is not None
            else OllamaLLMClient()
        )

        self.context = ContextAssembler(
            self.root,
            max_tokens=context_tokens,
        )

        self.validator = PlanValidator(
            self.root
        )

    def plan(
        self,
        task: str,
    ) -> PlannerResult:

        task = task.strip()

        if not task:
            raise ValueError(
                "Task cannot be empty."
            )

        context_package = (
            self.context.assemble(task)
        )

        formatted_context = (
            ContextFormatter.format(
                context_package
            )
        )

        prompt = build_planner_prompt(
            task,
            formatted_context,
        )

        response = self.llm.generate(
            system=PLANNER_SYSTEM_PROMPT,
            prompt=prompt,
        )

        parsed = PlanParser.parse(
            response.content
        )

        validated = self.validator.validate(
            parsed
        )

        return PlannerResult(
            plan=validated,
            model=response.model,
            context_tokens=(
                context_package.estimated_tokens
            ),
        )