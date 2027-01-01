from typing import Literal

from pydantic import BaseModel, Field

from orchestration.development_models import (
    DevelopmentAttempt
)

from orchestration.communication_models import (
    ReviewRequest,
    RevisionRequest,
    RevisionResult
)

from orchestration.review_models import ReviewRecord


CollaborativeStatus = Literal[
    "succeeded",
    "attempt_limit",
    "budget_exhausted",
    "stalled",
    "review_incomplete",
    "infrastructure_error",
    "agent_error"
]


DevelopmentAction = Literal[
    "initial_development",
    "review_revision",
    "acceptance_repair"
]

class ReviewInvocation(BaseModel):

    number: int

    outcome: Literal[
        "approved",
        "changes_requested",
        "incomplete",
        "error"
    ] = "error"

    review_record: ReviewRecord | None = None

    error: str | None = None

    api_requests: int = 0

    tool_history: list[dict] = Field(
        default_factory=list
    )

    api_retry_history: list[dict] = Field(
        default_factory=list
    )

class CollaborativeAttempt(DevelopmentAttempt):

    action: DevelopmentAction

    developer_objective: str

    revision_request: RevisionRequest | None = None

    revision_result: RevisionResult | None = None

    review_request: ReviewRequest | None = None

    review_record: ReviewRecord | None = None

    acceptance_workspace_digest: str | None = None

    developer_tool_history: list[dict] = Field(
        default_factory=list
    )

    reviewer_tool_history: list[dict] = Field(
        default_factory=list
    )

    developer_api_retry_history: list[dict] = Field(
        default_factory=list
    )

    review_invocations: list[ReviewInvocation] = Field(
        default_factory=list
    )


class CollaborativeResult(BaseModel):

    task_id: str

    objective: str

    status: CollaborativeStatus

    reason: str

    attempts: list[CollaborativeAttempt]

    api_requests: int

    executions: int

    input_tokens: int

    output_tokens: int

    estimated_cost_usd: float

    duration_seconds: float

    final_workspace_digest: str | None = None

    recovery_policy: dict = Field(
        default_factory=dict
    )

    @property
    def succeeded(self) -> bool:

        if self.status != "succeeded":

            return False

        if not self.attempts:

            return False

        last = self.attempts[-1]

        if (
            last.review_request is None
            or last.review_record is None
            or last.acceptance is None
        ):

            return False

        return (
            last.review_record.review.approved
            and last.acceptance.succeeded
            and last.review_request.task_id == self.task_id
            and last.review_record.task_id == self.task_id
            and last.acceptance.task_id == self.task_id
            and last.review_request.review_round
            == last.review_record.review_round
            == last.number
            and self.final_workspace_digest is not None
            and (
                self.final_workspace_digest
                == last.workspace_digest
                == last.review_request.workspace_digest
                == last.review_record.workspace_digest
                == last.acceptance_workspace_digest
            )
        )

    @property
    def attempt_count(self) -> int:

        return len(self.attempts)

    @property
    def review_count(self) -> int:

        return sum(
            attempt.review_record is not None
            for attempt in self.attempts
        )

    @property
    def review_revision_count(self) -> int:

        return sum(
            attempt.action == "review_revision"
            for attempt in self.attempts
        )

    @property
    def acceptance_repair_count(self) -> int:

        return sum(
            attempt.action == "acceptance_repair"
            for attempt in self.attempts
        )

    @property
    def review_invocation_count(self) -> int:

        return sum(
            len(attempt.review_invocations)
            for attempt in self.attempts
        )

    @property
    def review_retry_count(self) -> int:

        return sum(
            max(
                0,
                len(attempt.review_invocations) - 1
            )
            for attempt in self.attempts
        )

    @property
    def api_failure_count(self) -> int:

        return sum(
            len(attempt.developer_api_retry_history)
            + sum(
                len(invocation.api_retry_history)
                for invocation in
                attempt.review_invocations
            )
            for attempt in self.attempts
        )

    @property
    def api_retries_scheduled(self) -> int:

        histories = []

        for attempt in self.attempts:

            histories.extend(
                attempt.developer_api_retry_history
            )

            for invocation in (
                attempt.review_invocations
            ):

                histories.extend(
                    invocation.api_retry_history
                )

        return sum(
            event["retry_scheduled"]
            for event in histories
        )