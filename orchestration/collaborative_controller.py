from copy import deepcopy

from openai import OpenAIError
from pydantic import ValidationError

from agents.agent import Agent

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG,
    REVIEW_REVISION_DEVELOPER_CONFIG,
    WORKSPACE_REVIEWER_CONFIG
)

from agents.agent_runner import (
    AgentStepLimitExceeded,
    IncompleteAgentResponse,
    EmptyAgentResponse
)

from agents.code_reviewer import (
    CodeReviewer,
    InvalidReviewOutput
)

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluation,
    AcceptanceEvaluator
)

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    ExecutionError,
    InfrastructureFailure
)

from orchestration.budget import (
    TaskBudget,
    BudgetExceeded
)

from orchestration.development_controller import (
    workspace_digest,
    build_repair_objective
)

from orchestration.communication_models import (
    RevisionRequest
)

from orchestration.agent_communication import (
    create_review_request,
    execute_review,
    execute_revision,
    build_revision_objective,
    StaleReviewError,
    WorkspaceMismatchError
)

from orchestration.collaborative_models import (
    CollaborativeAttempt,
    CollaborativeResult,
    CollaborativeStatus,
    DevelopmentAction,
    ReviewInvocation
)

from dataclasses import asdict

from orchestration.recovery import RecoveryPolicy


def validate_acceptance_evaluation(
    suite: AcceptanceSuite,
    evaluation: AcceptanceEvaluation
) -> None:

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
        or evaluation.total_cases != len(suite.cases)
        or evaluation.passed_cases != actual_passed
    ):

        raise InfrastructureFailure(
            "Inconsistent acceptance evaluation."
        )

    if evaluation.status == "incomplete":

        raise InfrastructureFailure(
            "Independent acceptance evaluation incomplete."
        )

    if observed_ids != expected_ids:

        raise InfrastructureFailure(
            "Acceptance case results are incomplete "
            "or incorrectly ordered."
        )

    if any(
        result.execution.status == "infrastructure_error"
        for result in evaluation.results
    ):

        raise InfrastructureFailure(
            "Acceptance execution infrastructure failed."
        )

    if any(
        result.status == "passed"
        and (
            not result.execution.succeeded
            or result.execution.output_truncated
        )
        for result in evaluation.results
    ):

        raise InfrastructureFailure(
            "Acceptance case marked as passed "
            "despite unsuccessful execution."
        )

    expected_status = (
        "passed"
        if actual_passed == len(suite.cases)
        else "failed"
    )

    if evaluation.status != expected_status:

        raise InfrastructureFailure(
            "Acceptance status contradicts case results."
        )


class CollaborativeDevelopmentController:

    def __init__(
        self,
        developer: Agent,
        revision_developer: Agent,
        reviewer: CodeReviewer,
        evaluator: AcceptanceEvaluator,
        workspace: WorkspaceManager,
        budget: TaskBudget,
        *,
        recovery_policy: RecoveryPolicy | None = None
    ):

        agents = (
            developer,
            revision_developer,
            reviewer
        )

        for agent in agents:

            if agent.workspace is not workspace:

                raise WorkspaceMismatchError(
                    "All agents must share the "
                    "controller workspace."
                )

            if agent.runner.budget is not budget:

                raise ValueError(
                    "All agents must share the "
                    "controller budget."
                )

            if agent.runner.tracker is not budget.tracker:

                raise ValueError(
                    "All agents must share the "
                    "budget usage tracker."
                )

        if evaluator.executor.workspace is not workspace:

            raise WorkspaceMismatchError(
                "Evaluator uses a different workspace."
            )

        if evaluator.executor.budget is not budget:

            raise ValueError(
                "Evaluator uses a different task budget."
            )

        if developer.config != BACKEND_DEVELOPER_CONFIG:

            raise ValueError(
                "Initial developer must use the "
                "original backend developer configuration."
            )

        if (
            revision_developer.config
            != REVIEW_REVISION_DEVELOPER_CONFIG
        ):

            raise ValueError(
                "Revision developer configuration is invalid."
            )

        if reviewer.config != WORKSPACE_REVIEWER_CONFIG:

            raise ValueError(
                "Reviewer must use the read-only "
                "workspace reviewer configuration."
            )

        self.developer = developer

        self.revision_developer = revision_developer

        self.reviewer = reviewer

        self.evaluator = evaluator

        self.workspace = workspace

        self.budget = budget

        self.tracker = budget.tracker

        self.recovery_policy = (
            recovery_policy
            if recovery_policy is not None
            else RecoveryPolicy()
        )

        for agent in agents:

            agent.runner.api_retry_policy = (
                self.recovery_policy.api_retry
            )

        self._used = False


    def _resource_snapshot(self) -> dict:

        return {
            "api_requests": self.budget.api_requests,

            "executions": self.budget.executions,

            "input_tokens": (
                self.tracker.total_input_tokens
            ),

            "output_tokens": (
                self.tracker.total_output_tokens
            ),

            "estimated_cost_usd": (
                self.budget.estimated_cost_usd
            ),

            "duration_seconds": (
                self.budget.elapsed_seconds
            )
        }

    def _resource_delta(
        self,
        before: dict
    ) -> dict:

        after = self._resource_snapshot()

        return {
            key: after[key] - before[key]
            for key in before
        }

    def _record_attempt_usage(
        self,
        attempt: CollaborativeAttempt,
        before: dict
    ) -> None:

        usage = self._resource_delta(before)

        for key, value in usage.items():

            setattr(
                attempt,
                key,
                value
            )

    def _check_acceptance_capacity(
        self,
        suite: AcceptanceSuite
    ) -> None:

        self.budget.check()

        remaining = (
            self.budget.limits.max_executions
            - self.budget.executions
        )

        if remaining < len(suite.cases):

            raise BudgetExceeded(
                "insufficient_acceptance_executions"
            )

    def _execute_developer_action(
        self,
        attempt: CollaborativeAttempt
    ) -> None:

        agent = (
            self.revision_developer
            if attempt.action == "review_revision"
            else self.developer
        )

        # Prevent previous tool activity from being
        # associated with an unsuccessful new invocation.
        agent.runner.tool_history.clear()
        agent.runner.api_retry_history.clear()

        try:

            if attempt.action == "review_revision":

                if attempt.revision_request is None:

                    raise InfrastructureFailure(
                        "Review revision lacks a revision request."
                    )

                attempt.revision_result = execute_revision(
                    developer=agent,
                    workspace=self.workspace,
                    request=attempt.revision_request,
                    allow_writes=True
                )

                attempt.agent_response = (
                    attempt.revision_result.developer_response
                )

            else:

                attempt.agent_response = agent.run(
                    objective=attempt.developer_objective,
                    allow_writes=True
                )

        except AgentStepLimitExceeded:

            attempt.agent_step_limit_reached = True

            print(
                "Developer step limit reached. "
                "Reviewing the partial implementation."
            )

        finally:

            attempt.developer_tool_history = deepcopy(
                agent.runner.tool_history
            )

            attempt.developer_api_retry_history = deepcopy(
                agent.runner.api_retry_history
            )

    def _execute_review(
        self,
        attempt: CollaborativeAttempt,
        suite: AcceptanceSuite,
        objective: str
    ) -> None:

        self.budget.check()

        attempt.review_request = create_review_request(
            task_id=suite.task_id,
            objective=objective,
            review_round=attempt.number,
            workspace=self.workspace
        )

        expected_digest = (
            attempt.workspace_digest
        )

        if (
            attempt.review_request.workspace_digest
            != expected_digest
        ):

            raise StaleReviewError(
                "Workspace changed before review request."
            )

        max_invocations = (
            self.recovery_policy.max_review_retries
            + 1
        )

        runner = self.reviewer.runner

        recoverable_errors = (
            InvalidReviewOutput,
            AgentStepLimitExceeded,
            IncompleteAgentResponse,
            EmptyAgentResponse
        )

        for invocation_number in range(
            1,
            max_invocations + 1
        ):

            self.budget.check()

            if (
                self.budget.api_requests
                >= self.budget.limits.max_api_requests
            ):

                raise BudgetExceeded(
                    "api_requests"
                )

            if (
                workspace_digest(self.workspace)
                != expected_digest
            ):

                raise StaleReviewError(
                    "Workspace changed before "
                    "review invocation."
                )

            # Each invocation must establish its own
            # implementation inspection evidence.

            runner.tool_history.clear()

            runner.api_retry_history.clear()

            attempt.review_record = None

            invocation = ReviewInvocation(
                number=invocation_number
            )

            requests_before = (
                self.budget.api_requests
            )

            print(
                f"[Review invocation "
                f"{invocation_number}/"
                f"{max_invocations}]"
            )

            try:

                record = execute_review(
                    reviewer=self.reviewer,
                    workspace=self.workspace,
                    request=attempt.review_request
                )

                if (
                    record.task_id != suite.task_id
                    or record.review_round
                    != attempt.number
                    or record.workspace_digest
                    != expected_digest
                ):

                    raise InfrastructureFailure(
                        "Review record does not "
                        "match the current attempt."
                    )

                invocation.review_record = (
                    record
                )

                invocation.outcome = (
                    record.review.decision
                )

                attempt.review_record = record

            except recoverable_errors as error:

                invocation.error = (
                    type(error).__name__
                )

                print(
                    "[Recoverable review failure] "
                    f"{invocation.error}"
                )

                if (
                    invocation_number
                    == max_invocations
                ):

                    raise

            except Exception as error:

                # Record unexpected or permanent
                # failures, but never retry them.

                invocation.error = (
                    type(error).__name__
                )

                raise

            finally:

                invocation.api_requests = (
                    self.budget.api_requests
                    - requests_before
                )

                invocation.tool_history = deepcopy(
                    runner.tool_history
                )

                invocation.api_retry_history = (
                    deepcopy(
                        runner.api_retry_history
                    )
                )

                attempt.reviewer_tool_history = (
                    deepcopy(
                        runner.tool_history
                    )
                )

                attempt.review_invocations.append(
                    invocation
                )

                # Check integrity even when the
                # reviewer raises an exception.

                if (
                    workspace_digest(self.workspace)
                    != expected_digest
                ):

                    attempt.review_record = None

                    invocation.outcome = "error"

                    invocation.error = (
                        "StaleReviewError"
                    )

                    raise StaleReviewError(
                        "Workspace changed during "
                        "review invocation."
                    )

            if attempt.review_record is not None:

                decision = (
                    attempt.review_record
                    .review.decision
                )

                print(
                    f"[Review] {decision}"
                )

                if decision != "incomplete":

                    return

            if (
                invocation_number
                == max_invocations
            ):

                # Preserve a final incomplete review.
                # The main controller will terminate
                # as review_incomplete.

                return

            print(
                "[Recovery] Starting a fresh "
                "independent review."
            )


    def _execute_acceptance(
        self,
        attempt: CollaborativeAttempt,
        suite: AcceptanceSuite
    ) -> None:

        self._check_acceptance_capacity(suite)

        before = workspace_digest(
            self.workspace
        )

        if (
            before != attempt.workspace_digest
            or attempt.review_record is None
            or not attempt.review_record.review.approved
            or before != attempt.review_record.workspace_digest
        ):

            raise StaleReviewError(
                "Acceptance requires approval of "
                "the current implementation."
            )

        attempt.acceptance = self.evaluator.evaluate(
            suite
        )

        validate_acceptance_evaluation(
            suite,
            attempt.acceptance
        )

        after = workspace_digest(
            self.workspace
        )

        if before != after:

            raise InfrastructureFailure(
                "Workspace changed during "
                "independent acceptance evaluation."
            )

        attempt.acceptance_workspace_digest = after

        print(
            "[Acceptance] "
            f"{attempt.acceptance.passed_cases}/"
            f"{attempt.acceptance.total_cases}"
        )


    def run(
        self,
        objective: str,
        suite: AcceptanceSuite,
        *,
        allow_writes: bool = False
    ) -> CollaborativeResult:

        if self._used:

            raise RuntimeError(
                "CollaborativeDevelopmentController "
                "is single-use."
            )

        if not objective.strip():

            raise ValueError(
                "Programming objective cannot be empty."
            )

        if allow_writes is not True:

            raise PermissionError(
                "Collaborative development requires "
                "explicit authorization."
            )

        suite = AcceptanceSuite.model_validate(
            suite.model_dump()
        )

        if (
            not suite.task_id.strip()
            or suite.task_id != suite.task_id.strip()
        ):

            raise ValueError(
                "Invalid acceptance task identifier."
            )

        self._used = True

        run_start = self._resource_snapshot()

        attempts: list[CollaborativeAttempt] = []

        failed_digests: set[str] = set()

        repeated_attempts = 0

        action: DevelopmentAction = (
            "initial_development"
        )

        current_objective = objective

        pending_revision = None

        expected_digest = None

        def finish(
            status: CollaborativeStatus,
            reason: str
        ) -> CollaborativeResult:

            try:

                final_digest = workspace_digest(
                    self.workspace
                )

            except (ValueError, OSError):

                final_digest = None

                if status == "succeeded":

                    status = "infrastructure_error"

                    reason = (
                        "Could not verify the final workspace."
                    )

            result = CollaborativeResult(
                task_id=suite.task_id,
                objective=objective,
                status=status,
                reason=reason,
                attempts=attempts.copy(),
                final_workspace_digest=final_digest,
                **self._resource_delta(run_start),
                recovery_policy=asdict(
                    self.recovery_policy
                ),
            )

            if status == "succeeded" and not result.succeeded:

                result.status = "infrastructure_error"

                result.reason = (
                    "Final implementation, review, and "
                    "acceptance results are inconsistent."
                )

            return result

        for number in range(
            1,
            self.budget.limits.max_attempts + 1
        ):

            # Check resources before starting another attempt.

            try:

                self.budget.check()

                if (
                    self.budget.api_requests
                    >= self.budget.limits.max_api_requests
                ):

                    raise BudgetExceeded("api_requests")

                self._check_acceptance_capacity(suite)

            except BudgetExceeded as error:

                return finish(
                    "budget_exhausted",
                    str(error)
                )

            attempt = CollaborativeAttempt(
                number=number,
                action=action,
                developer_objective=current_objective,
                revision_request=pending_revision
            )

            attempts.append(attempt)

            attempt_start = self._resource_snapshot()

            terminal_status: CollaborativeStatus | None = None

            terminal_reason = ""

            try:

                print(
                    f"\n[Collaborative attempt {number}] "
                    f"{action}"
                )

                # Reject stale state before modifying files.

                if (
                    expected_digest is not None
                    and workspace_digest(self.workspace)
                    != expected_digest
                ):

                    raise StaleReviewError(
                        "Workspace changed between attempts."
                    )

                # Stage 1: Implement or revise.

                self._execute_developer_action(
                    attempt
                )

                attempt.workspace_digest = (
                    workspace_digest(self.workspace)
                )

                if (
                    attempt.revision_result is not None
                    and attempt.revision_result
                    .resulting_workspace_digest
                    != attempt.workspace_digest
                ):

                    raise StaleReviewError(
                        "Workspace changed after revision."
                    )

                # Stage 2: Independently review.

                self._execute_review(
                    attempt,
                    suite,
                    objective
                )

                review = attempt.review_record.review

                next_action = None

                next_objective = None

                next_revision = None

                if review.decision == "incomplete":

                    terminal_status = "review_incomplete"

                    terminal_reason = (
                        "Reviewer could not establish "
                        "sufficient implementation evidence."
                    )

                elif review.decision == "changes_requested":

                    next_revision = RevisionRequest(
                        review_request=attempt.review_request,
                        review_record=attempt.review_record
                    )

                    next_objective = (
                        build_revision_objective(
                            next_revision
                        )
                    )

                    next_action = "review_revision"

                else:

                    # Stage 3: Trusted independent evaluation.

                    self._execute_acceptance(
                        attempt,
                        suite
                    )

                    if attempt.acceptance.succeeded:

                        terminal_status = "succeeded"

                        terminal_reason = (
                            "Independent review and all "
                            "acceptance cases passed."
                        )

                    else:

                        next_action = "acceptance_repair"

                        next_objective = (
                            build_repair_objective(
                                objective=objective,
                                evaluation=attempt.acceptance,
                                attempt_number=number + 1
                            )
                        )

                # Stage 4: Determine whether to continue.

                if terminal_status is None:

                    self.budget.check()

                    digest = attempt.workspace_digest

                    if digest in failed_digests:

                        repeated_attempts += 1

                    else:

                        repeated_attempts = 0

                    failed_digests.add(digest)

                    if (
                        repeated_attempts
                        >= self.budget.limits
                        .max_unchanged_attempts
                    ):

                        terminal_status = "stalled"

                        terminal_reason = (
                            "Repeated unsuccessful "
                            "workspace revisions."
                        )

                    elif (
                        number
                        == self.budget.limits.max_attempts
                    ):

                        terminal_status = "attempt_limit"

                        terminal_reason = (
                            "Maximum collaborative "
                            "development attempts reached."
                        )

                    else:

                        if (
                            next_action is None
                            or next_objective is None
                        ):

                            raise InfrastructureFailure(
                                "No valid workflow transition."
                            )

                        action = next_action

                        current_objective = next_objective

                        pending_revision = next_revision

                        expected_digest = digest

            except BudgetExceeded as error:

                attempt.error = str(error)

                terminal_status = "budget_exhausted"

                terminal_reason = str(error)

            except (
                InfrastructureFailure,
                ExecutionError,
                StaleReviewError,
                WorkspaceMismatchError,
                ValidationError,
                OSError,
                ValueError
            ) as error:

                attempt.error = type(error).__name__

                terminal_status = "infrastructure_error"

                terminal_reason = (
                    "Infrastructure or state validation "
                    f"failed: {type(error).__name__}"
                )

            except (
                InvalidReviewOutput,
                AgentStepLimitExceeded,
                OpenAIError,
                RuntimeError
            ) as error:

                attempt.error = type(error).__name__

                terminal_status = "agent_error"

                terminal_reason = (
                    "Agent execution failed: "
                    f"{type(error).__name__}"
                )

            finally:

                if attempt.workspace_digest is None:

                    try:

                        attempt.workspace_digest = (
                            workspace_digest(
                                self.workspace
                            )
                        )

                    except (ValueError, OSError):

                        # Do not conceal the original failure
                        # if the workspace cannot be inspected.
                        pass

                self._record_attempt_usage(
                    attempt,
                    attempt_start
                )

            if terminal_status is not None:

                return finish(
                    terminal_status,
                    terminal_reason
                )

        return finish(
            "attempt_limit",
            "Collaborative attempt allowance exhausted."
        )