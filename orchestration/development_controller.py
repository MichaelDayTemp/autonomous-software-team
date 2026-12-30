import hashlib
import json

from collections import Counter

from openai import OpenAIError

from agents.agent import Agent
from agents.agent_runner import AgentStepLimitExceeded

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import (
    ExecutionError,
    InfrastructureFailure
)

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluation,
    AcceptanceEvaluator
)

from orchestration.budget import (
    TaskBudget,
    BudgetExceeded
)

from orchestration.development_models import (
    DevelopmentAttempt,
    DevelopmentResult,
    DevelopmentStatus
)


def workspace_digest(
    workspace: WorkspaceManager
) -> str:

    snapshot = workspace.snapshot()

    serialized = json.dumps(
        snapshot,
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def build_repair_objective(
    objective: str,
    evaluation: AcceptanceEvaluation,
    attempt_number: int
) -> str:

    failures = Counter(
        result.status
        for result in evaluation.results
        if result.status != "passed"
    )

    execution_failures = Counter(
        result.execution.status
        for result in evaluation.results
        if result.status == "execution_error"
    )

    return f"""
Original programming objective:

{objective}

Independent evaluation feedback:

- Repair attempt: {attempt_number}
- Cases passed: {evaluation.passed_cases}
- Total cases: {evaluation.total_cases}
- Failure categories: {json.dumps(dict(failures))}
- Execution failure categories:
  {json.dumps(dict(execution_failures))}

The current workspace contains your previous implementation.

Inspect the existing source code and developer tests.

Diagnose the underlying implementation defects and make
targeted corrections. Add or improve meaningful unit tests
where appropriate.

Run developer tests and inspect their actual results.

Do not hard-code particular acceptance cases or attempt
to access independent evaluation fixtures.

Preserve unrelated working functionality.

Report completed changes and remaining limitations.
""".strip()


class DevelopmentController:

    def __init__(
        self,
        developer: Agent,
        evaluator: AcceptanceEvaluator,
        workspace: WorkspaceManager,
        budget: TaskBudget
    ):

        if evaluator.executor.workspace is not workspace:

            raise ValueError(
                "Evaluator uses a different workspace."
            )

        if evaluator.executor.budget is not budget:

            raise ValueError(
                "Evaluator uses a different task budget."
            )

        if developer.runner.budget is not budget:

            raise ValueError(
                "Developer uses a different task budget."
            )

        if developer.runner.tracker is not budget.tracker:

            raise ValueError(
                "Developer uses a different usage tracker."
            )

        self.developer = developer

        self.evaluator = evaluator

        self.workspace = workspace

        self.budget = budget

        self.tracker: UsageTracker = budget.tracker

        self._used = False


    def run(
        self,
        objective: str,
        suite: AcceptanceSuite,
        *,
        allow_writes: bool = False
    ) -> DevelopmentResult:

        if self._used:

            raise RuntimeError(
                "DevelopmentController is single-use."
            )

        if not objective.strip():

            raise ValueError(
                "Programming objective cannot be empty."
            )

        if allow_writes is not True:

            raise PermissionError(
                "Autonomous development requires "
                "explicit authorization."
            )

        self._used = True

        # Freeze the host-controlled evaluation definition
        # for this task.
        suite = suite.model_copy(deep=True)

        attempts: list[DevelopmentAttempt] = []

        failed_digests: set[str] = set()

        unchanged_attempts = 0

        current_objective = objective

        initial_input_tokens = (
            self.tracker.total_input_tokens
        )

        initial_output_tokens = (
            self.tracker.total_output_tokens
        )

        def finish(
            status: DevelopmentStatus,
            reason: str
        ) -> DevelopmentResult:

            try:

                final_digest = workspace_digest(
                    self.workspace
                )

            except (ValueError, OSError):

                final_digest = None

                if status == "succeeded":

                    status = "infrastructure_error"

                    reason = (
                        "Could not verify final workspace."
                    )

            if status == "succeeded":

                if (
                    not attempts
                    or attempts[-1].workspace_digest
                    != final_digest
                ):

                    status = "infrastructure_error"

                    reason = (
                        "Workspace changed after evaluation."
                    )

            return DevelopmentResult(
                task_id=suite.task_id,
                objective=objective,
                status=status,
                reason=reason,
                attempts=attempts.copy(),
                api_requests=self.budget.api_requests,
                executions=self.budget.executions,
                input_tokens=(
                    self.tracker.total_input_tokens
                    - initial_input_tokens
                ),
                output_tokens=(
                    self.tracker.total_output_tokens
                    - initial_output_tokens
                ),
                estimated_cost_usd=(
                    self.budget.estimated_cost_usd
                ),
                duration_seconds=(
                    self.budget.elapsed_seconds
                ),
                final_workspace_digest=final_digest
            )

        for number in range(
            1,
            self.budget.limits.max_attempts + 1
        ):

            try:

                self.budget.check()

                if (
                    self.budget.api_requests
                    >= self.budget.limits.max_api_requests
                ):

                    raise BudgetExceeded("api_requests")

                remaining_executions = (
                    self.budget.limits.max_executions
                    - self.budget.executions
                )

                if remaining_executions < len(suite.cases):

                    raise BudgetExceeded(
                        "insufficient_acceptance_executions"
                    )

            except BudgetExceeded as error:

                return finish(
                    "budget_exhausted",
                    str(error)
                )

            attempt = DevelopmentAttempt(
                number=number
            )

            attempts.append(attempt)

            started = self.budget.elapsed_seconds

            initial_requests = self.budget.api_requests

            initial_executions = self.budget.executions

            initial_cost = self.budget.estimated_cost_usd

            attempt_input_tokens = (
                self.tracker.total_input_tokens
            )

            attempt_output_tokens = (
                self.tracker.total_output_tokens
            )

            terminal_status = None

            terminal_reason = None

            try:

                print(
                    f"\n[Development attempt {number}]"
                )

                try:

                    attempt.agent_response = (
                        self.developer.run(
                            objective=current_objective,
                            allow_writes=True
                        )
                    )

                except AgentStepLimitExceeded:

                    attempt.agent_step_limit_reached = True

                    print(
                        "Agent step limit reached. "
                        "Evaluating partial implementation."
                    )

                attempt.workspace_digest = (
                    workspace_digest(self.workspace)
                )

                self.budget.check()

                remaining_executions = (
                    self.budget.limits.max_executions
                    - self.budget.executions
                )

                if remaining_executions < len(suite.cases):

                    raise BudgetExceeded(
                        "insufficient_acceptance_executions"
                    )

                evaluation = self.evaluator.evaluate(
                    suite
                )

                attempt.acceptance = evaluation

                # Verify that evaluation refers to the
                # same task and complete acceptance suite.
                expected_ids = [
                    case.id
                    for case in suite.cases
                ]

                observed_ids = [
                    result.case_id
                    for result in evaluation.results
                ]

                actual_passed = sum(
                    result.status == "passed"
                    for result in evaluation.results
                )

                if (
                    evaluation.task_id != suite.task_id
                    or evaluation.total_cases
                    != len(suite.cases)
                    or evaluation.passed_cases
                    != actual_passed
                ):

                    raise InfrastructureFailure(
                        "Inconsistent acceptance result."
                    )

                if (
                    evaluation.status == "incomplete"
                    or any(
                        result.execution.status
                        == "infrastructure_error"
                        for result in evaluation.results
                    )
                ):

                    raise InfrastructureFailure(
                        "Independent evaluation incomplete."
                    )

                if observed_ids != expected_ids:

                    raise InfrastructureFailure(
                        "Acceptance case results are incomplete "
                        "or incorrectly ordered."
                    )

                if (
                    workspace_digest(self.workspace)
                    != attempt.workspace_digest
                ):

                    raise InfrastructureFailure(
                        "Workspace changed during evaluation."
                    )

                if (
                    evaluation.status == "passed"
                    and not evaluation.succeeded
                ):

                    raise InfrastructureFailure(
                        "Acceptance status is inconsistent."
                    )

                print(
                    "[Acceptance] "
                    f"{evaluation.passed_cases}/"
                    f"{evaluation.total_cases}"
                )

                # A successful, complete evaluation takes
                # precedence over starting any further work.
                if evaluation.succeeded:

                    terminal_status = "succeeded"

                    terminal_reason = (
                        "All independent acceptance "
                        "cases passed."
                    )

                else:

                    self.budget.check()

                    digest = attempt.workspace_digest

                    if digest in failed_digests:

                        unchanged_attempts += 1

                    else:

                        unchanged_attempts = 0

                    failed_digests.add(digest)

                    if (
                        unchanged_attempts
                        >= self.budget.limits
                        .max_unchanged_attempts
                    ):

                        terminal_status = "stalled"

                        terminal_reason = (
                            "Repeated unsuccessful "
                            "workspace states."
                        )

                    elif (
                        number
                        == self.budget.limits.max_attempts
                    ):

                        terminal_status = "attempt_limit"

                        terminal_reason = (
                            "Maximum development attempts "
                            "reached without acceptance."
                        )

                    else:

                        current_objective = (
                            build_repair_objective(
                                objective=objective,
                                evaluation=evaluation,
                                attempt_number=number + 1
                            )
                        )

            except BudgetExceeded as error:

                attempt.error = str(error)

                terminal_status = "budget_exhausted"

                terminal_reason = str(error)

            except (InfrastructureFailure, ExecutionError) as error:

                attempt.error = str(error)

                terminal_status = "infrastructure_error"

                terminal_reason = str(error)

            except (OpenAIError, RuntimeError) as error:

                attempt.error = type(error).__name__

                terminal_status = "agent_error"

                terminal_reason = (
                    f"Agent execution failed: "
                    f"{type(error).__name__}"
                )

            except (ValueError, OSError) as error:

                attempt.error = type(error).__name__

                terminal_status = "infrastructure_error"

                terminal_reason = (
                    "Task validation or filesystem "
                    f"operation failed: {type(error).__name__}"
                )

            finally:

                attempt.api_requests = (
                    self.budget.api_requests
                    - initial_requests
                )

                attempt.executions = (
                    self.budget.executions
                    - initial_executions
                )

                attempt.estimated_cost_usd = (
                    self.budget.estimated_cost_usd
                    - initial_cost
                )

                attempt.input_tokens = (
                    self.tracker.total_input_tokens
                    - attempt_input_tokens
                )

                attempt.output_tokens = (
                    self.tracker.total_output_tokens
                    - attempt_output_tokens
                )

                attempt.duration_seconds = (
                    self.budget.elapsed_seconds
                    - started
                )

            if terminal_status is not None:

                return finish(
                    terminal_status,
                    terminal_reason
                )

        return finish(
            "attempt_limit",
            "Development attempt allowance exhausted."
        )