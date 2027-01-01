import json

from pydantic import ValidationError

from agents.agent import Agent

from agents.agent_profiles import (
    CODE_REVIEWER_CONFIG,
    WORKSPACE_REVIEWER_CONFIG
)

from core.review_schemas import CodeReview

from core.usage_tracker import (
    UsageTracker,
    MODEL_PRICING
)

from orchestration.budget import TaskBudget

from sandbox.workspace_manager import WorkspaceManager

from tools.tool_registry import ToolRegistry

from tools.filesystem_tools import (
    FilesystemToolRegistry
)


class InvalidReviewOutput(RuntimeError):
    """The reviewer returned an invalid structured review."""


class CodeReviewer(Agent):

    def _request_review(
        self,
        review_input: dict
    ) -> CodeReview:

        response = self.run(
            objective=json.dumps(
                review_input,
                indent=2
            ),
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

    def review(
        self,
        objective: str,
        implementation_evidence: str
    ) -> CodeReview:

        if self.config.allowed_tools:

            raise ValueError(
                "Use review_workspace() for "
                "workspace-enabled reviewers."
            )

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

        return self._request_review({
            "programming_objective": objective,
            "implementation_evidence": (
                implementation_evidence
            )
        })

    def review_workspace(
        self,
        objective: str,
        validation_evidence: str = ""
    ) -> CodeReview:

        if not objective.strip():

            raise ValueError(
                "Review objective cannot be empty."
            )

        if not {
            "list_files",
            "read_file"
        }.issubset(self.config.allowed_tools):

            raise ValueError(
                "Reviewer is not configured for "
                "workspace inspection."
            )

        review = self._request_review({
            "programming_objective": objective,
            "inspection_mode": "workspace",
            "validation_evidence": validation_evidence
        })

        inspected_file = any(
            event["name"] == "read_file"
            and event["success"]
            for event in self.runner.tool_history
        )

        if review.approved and not inspected_file:

            return CodeReview(
                decision="incomplete",
                summary=(
                    "Approval was rejected because "
                    "no workspace files were "
                    "successfully inspected."
                ),
                findings=[],
                validation_requirements=[
                    "Read the relevant implementation "
                    "files before issuing approval."
                ]
            )

        return review


def build_code_reviewer_registry(
    workspace: WorkspaceManager
) -> ToolRegistry:

    registry = FilesystemToolRegistry(workspace)

    return registry.restricted_to(
        WORKSPACE_REVIEWER_CONFIG.allowed_tools
    )


def create_code_reviewer(
    client,
    model: str,
    tracker: UsageTracker,
    budget: TaskBudget | None = None,
    workspace: WorkspaceManager | None = None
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

    if workspace is None:

        config = CODE_REVIEWER_CONFIG

        registry = ToolRegistry()

    else:

        config = WORKSPACE_REVIEWER_CONFIG

        registry = build_code_reviewer_registry(
            workspace
        )

    return CodeReviewer(
        config=config,
        client=client,
        model=model,
        tracker=tracker,
        registry=registry,
        budget=budget,
        workspace=workspace
    )