import json

from pydantic import ValidationError

from agents.agent import Agent

from agents.agent_profiles import (
    CODE_REVIEWER_CONFIG
)

from core.review_schemas import CodeReview

from core.usage_tracker import (
    UsageTracker,
    MODEL_PRICING
)

from orchestration.budget import TaskBudget

from tools.tool_registry import ToolRegistry


class InvalidReviewOutput(RuntimeError):
    """The reviewer returned an invalid structured review."""


class CodeReviewer(Agent):

    def review(
        self,
        objective: str,
        implementation_evidence: str
    ) -> CodeReview:

        if not objective.strip():

            raise ValueError(
                "Review objective cannot be empty."
            )

        if not implementation_evidence.strip():

            return CodeReview(
                decision="incomplete",
                summary=(
                    "No implementation evidence was supplied."
                ),
                findings=[],
                validation_requirements=[
                    "Provide the implementation for review."
                ]
            )

        review_input = json.dumps(
            {
                "programming_objective": objective,
                "implementation_evidence": (
                    implementation_evidence
                )
            },
            indent=2
        )

        response = self.run(
            objective=review_input,
            allow_writes=False,
            response_schema=CodeReview
        )

        try:

            return CodeReview.model_validate_json(
                response
            )

        except ValidationError as error:

            raise InvalidReviewOutput(
                "The reviewer returned an invalid code review."
            ) from error


def create_code_reviewer(
    client,
    model: str,
    tracker: UsageTracker,
    budget: TaskBudget | None = None
) -> CodeReviewer:

    if model not in MODEL_PRICING:

        raise ValueError(
            f"Unsupported model for usage tracking: {model}"
        )

    if budget is not None:

        if budget.tracker is not tracker:

            raise ValueError(
                "Agent and budget must share a usage tracker."
            )

    registry = ToolRegistry()

    return CodeReviewer(
        config=CODE_REVIEWER_CONFIG,
        client=client,
        model=model,
        tracker=tracker,
        registry=registry,
        budget=budget
    )