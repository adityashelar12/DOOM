from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PlanAction(str, Enum):
    INSPECT = "inspect"
    CREATE = "create"
    MODIFY = "modify"
    DELETE = "delete"
    TEST = "test"
    VALIDATE = "validate"


class PlanRisk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PlanStep(BaseModel):
    """One proposed operation in an execution plan."""

    model_config = ConfigDict(
        extra="forbid",
    )

    id: int = Field(ge=1)
    action: PlanAction

    description: str = Field(
        min_length=1,
        max_length=1000,
    )

    targets: list[str] = Field(
        default_factory=list,
        max_length=50,
    )

    depends_on: list[int] = Field(
        default_factory=list,
        max_length=50,
    )

    risk: PlanRisk = PlanRisk.LOW

    requires_confirmation: bool = False

    @model_validator(mode="after")
    def validate_step(self) -> "PlanStep":
        if self.id in self.depends_on:
            raise ValueError(
                "A plan step cannot depend on itself."
            )

        if self.action in {
            PlanAction.CREATE,
            PlanAction.MODIFY,
            PlanAction.DELETE,
        } and not self.targets:
            raise ValueError(
                f"{self.action.value} requires at least one target."
            )

        return self


class ExecutionPlan(BaseModel):
    """Structured plan proposed by the planner."""

    model_config = ConfigDict(
        extra="forbid",
    )

    objective: str = Field(
        min_length=1,
        max_length=2000,
    )

    summary: str = Field(
        min_length=1,
        max_length=3000,
    )

    steps: list[PlanStep] = Field(
        min_length=1,
        max_length=100,
    )

    assumptions: list[str] = Field(
        default_factory=list,
        max_length=50,
    )

    risks: list[str] = Field(
        default_factory=list,
        max_length=50,
    )


class PlannerResult(BaseModel):
    """Final validated output of the planning subsystem."""

    plan: ExecutionPlan
    model: str
    context_tokens: int = Field(ge=0)