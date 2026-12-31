import json
import re

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluation
)

from orchestration.development_models import (
    DevelopmentResult
)


Difficulty = Literal[
    "easy",
    "medium",
    "hard"
]


TrialStatus = Literal[
    "passed",
    "failed",
    "not_evaluated",
    "infrastructure_error"
]


class BenchmarkTask(BaseModel):

    model_config = ConfigDict(
        frozen=True,
        extra="forbid"
    )

    task_id: str

    difficulty: Difficulty

    objective: str = Field(min_length=1)

    development_suite: AcceptanceSuite

    held_out_suite: AcceptanceSuite

    @model_validator(mode="after")
    def validate_task(self):

        if not re.fullmatch(
            r"[a-z][a-z0-9_]{0,63}",
            self.task_id
        ):

            raise ValueError(
                "Invalid benchmark task ID."
            )

        development = self.development_suite

        held_out = self.held_out_suite

        if (
            development.module != held_out.module
            or development.function != held_out.function
        ):

            raise ValueError(
                "Acceptance suites must target "
                "the same function."
            )

        if (
            development.task_id
            != f"{self.task_id}_development"
        ):

            raise ValueError(
                "Invalid development suite ID."
            )

        if (
            held_out.task_id
            != f"{self.task_id}_held_out"
        ):

            raise ValueError(
                "Invalid held-out suite ID."
            )

        def encode_inputs(suite):

            return [
                json.dumps(
                    case.args,
                    sort_keys=True,
                    separators=(",", ":"),
                    allow_nan=False
                )
                for case in suite.cases
            ]

        development_inputs = encode_inputs(
            development
        )

        held_out_inputs = encode_inputs(
            held_out
        )

        if (
            len(development_inputs)
            != len(set(development_inputs))
            or len(held_out_inputs)
            != len(set(held_out_inputs))
        ):

            raise ValueError(
                "Duplicate inputs within an "
                "acceptance suite."
            )

        if (
            set(development_inputs)
            & set(held_out_inputs)
        ):

            raise ValueError(
                "Development and held-out inputs overlap."
            )

        return self


class BenchmarkCondition(BaseModel):

    model_config = ConfigDict(
        frozen=True,
        extra="forbid"
    )

    name: str

    max_attempts: int = Field(
        ge=1,
        le=10
    )

    @model_validator(mode="after")
    def validate_name(self):

        if not re.fullmatch(
            r"[a-z][a-z0-9_]{0,63}",
            self.name
        ):

            raise ValueError(
                "Invalid condition name."
            )

        return self


class TrialSpec(BaseModel):

    model_config = ConfigDict(frozen=True)

    trial_id: str

    task_id: str

    condition: BenchmarkCondition

    repetition: int = Field(ge=1)


class TrialResult(BaseModel):

    spec: TrialSpec

    difficulty: Difficulty

    model: str

    status: TrialStatus

    development: DevelopmentResult | None = None

    held_out: AcceptanceEvaluation | None = None

    evaluation_executions: int = 0

    evaluation_seconds: float = 0.0

    duration_seconds: float = 0.0

    workspace_path: str

    error: str | None = None

    @property
    def succeeded(self) -> bool:

        return (
            self.status == "passed"
            and self.held_out is not None
            and self.held_out.succeeded
            and all(
                case.status == "passed"
                for case in self.held_out.results
            )
        )

    @property
    def estimated_cost_usd(self) -> float:

        if self.development is None:

            return 0.0

        return self.development.estimated_cost_usd

    @property
    def development_succeeded(self) -> bool:

        return (
            self.development is not None
            and self.development.succeeded
        )

    @property
    def repair_attempts(self) -> int:

        if self.development is None:

            return 0

        return max(
            0,
            self.development.attempt_count - 1
        )


class BenchmarkSummary(BaseModel):

    condition: str

    total_trials: int

    successful_trials: int

    failed_trials: int

    unevaluated_trials: int

    infrastructure_errors: int

    task_success_rate: float

    evaluation_coverage: float

    development_success_rate: float

    held_out_cases_passed: int

    held_out_cases_evaluated: int

    held_out_case_pass_rate: float | None

    total_estimated_cost_usd: float

    mean_estimated_cost_usd: float

    cost_per_success_usd: float | None

    mean_duration_seconds: float

    median_duration_seconds: float

    mean_development_seconds: float | None

    mean_evaluation_seconds: float

    mean_api_requests: float

    mean_input_tokens: float

    mean_output_tokens: float

    mean_sandbox_executions: float

    mean_repair_attempts: float

    initial_failed_trials: int

    recovered_trials: int

    recovery_rate: float | None

    termination_reasons: dict[str, int]