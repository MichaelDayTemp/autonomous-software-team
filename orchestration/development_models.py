from typing import Literal

from pydantic import BaseModel, Field

from evaluation.acceptance_evaluator import (
    AcceptanceEvaluation
)


DevelopmentStatus = Literal[
    "succeeded",
    "attempt_limit",
    "budget_exhausted",
    "stalled",
    "infrastructure_error",
    "agent_error"
]


class DevelopmentAttempt(BaseModel):

    number: int = Field(ge=1)

    agent_response: str | None = None

    agent_step_limit_reached: bool = False

    workspace_digest: str | None = None

    acceptance: AcceptanceEvaluation | None = None

    api_requests: int = 0

    executions: int = 0

    input_tokens: int = 0

    output_tokens: int = 0

    estimated_cost_usd: float = 0.0

    duration_seconds: float = 0.0

    error: str | None = None


class DevelopmentResult(BaseModel):

    task_id: str

    objective: str

    status: DevelopmentStatus

    reason: str

    attempts: list[DevelopmentAttempt]

    api_requests: int

    executions: int

    input_tokens: int

    output_tokens: int

    estimated_cost_usd: float

    duration_seconds: float

    final_workspace_digest: str | None = None

    @property
    def succeeded(self) -> bool:

        return (
            self.status == "succeeded"
            and bool(self.attempts)
            and self.attempts[-1].acceptance is not None
            and self.attempts[-1].acceptance.succeeded
            and self.final_workspace_digest
            == self.attempts[-1].workspace_digest
            and self.final_workspace_digest is not None
        )

    @property
    def attempt_count(self) -> int:

        return len(self.attempts)