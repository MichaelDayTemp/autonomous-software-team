import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock


from openai import OpenAIError

from agents.agent_runner import (
    IncompleteAgentResponse
)

from orchestration.recovery import RecoveryPolicy

from orchestration.development_controller import (
    workspace_digest
)

from sandbox.docker_executor import (
    InfrastructureFailure
)

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG,
    REVIEW_REVISION_DEVELOPER_CONFIG,
    WORKSPACE_REVIEWER_CONFIG
)

from agents.agent_runner import AgentStepLimitExceeded

from agents.code_reviewer import InvalidReviewOutput

from core.review_schemas import (
    CodeReview,
    ReviewFinding
)

from core.usage_tracker import UsageTracker

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluation,
    AcceptanceCaseResult
)

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import ExecutionResult

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits
)

from orchestration.collaborative_models import (
    CollaborativeResult
)

from orchestration.collaborative_controller import (
    CollaborativeDevelopmentController
)

from orchestration.agent_communication import (
    WorkspaceMismatchError
)


MODEL = "gpt-6-luna"

OBJECTIVE = (
    "Implement safe_first(values) in solution.py. "
    "Return None for an empty list and otherwise "
    "return the first element."
)

DEFECTIVE_SOURCE = (
    "def safe_first(values):\n"
    "    return values[0]\n"
)

CORRECT_SOURCE = (
    "def safe_first(values):\n"
    "    if not values:\n"
    "        return None\n"
    "    return values[0]\n"
)


def approved_review():

    return CodeReview(
        decision="approved",
        summary="No blocking defects identified.",
        findings=[],
        validation_requirements=[]
    )


def rejected_review():

    return CodeReview(
        decision="changes_requested",
        summary="The implementation requires correction.",
        findings=[
            ReviewFinding(
                severity="high",
                category="correctness",
                file_path="solution.py",
                line_number=None,
                description="Empty input is handled incorrectly.",
                recommendation="Handle empty lists explicitly.",
                blocking=True
            )
        ],
        validation_requirements=[
            "Verify empty-list behavior."
        ]
    )


def incomplete_review():

    return CodeReview(
        decision="incomplete",
        summary="Insufficient implementation evidence.",
        findings=[],
        validation_requirements=[
            "Inspect the implementation."
        ]
    )


def make_evaluation(passed: bool = True):

    execution = ExecutionResult(
        status="completed",
        exit_code=0,
        stdout="",
        stderr="",
        duration_seconds=0.01
    )

    result = AcceptanceCaseResult(
        case_id="empty",
        status="passed" if passed else "failed",
        actual=None if passed else 123,
        execution=execution
    )

    return AcceptanceEvaluation(
        task_id="safe_first",
        status="passed" if passed else "failed",
        total_cases=1,
        passed_cases=int(passed),
        results=[result]
    )


class TestCollaborativeController(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        self.workspace = WorkspaceManager(
            self.root / "workspace"
        )

        self.tracker = UsageTracker()

        self.budget = TaskBudget(
            limits=DevelopmentLimits(),
            tracker=self.tracker
        )

        self.suite = AcceptanceSuite.model_validate({
            "task_id": "safe_first",
            "module": "solution",
            "function": "safe_first",
            "cases": [
                {
                    "id": "empty",
                    "args": [[]],
                    "expected": None
                }
            ]
        })

        self.developer = self.make_agent(
            BACKEND_DEVELOPER_CONFIG
        )

        self.revision_developer = self.make_agent(
            REVIEW_REVISION_DEVELOPER_CONFIG
        )

        self.reviewer = self.make_agent(
            WORKSPACE_REVIEWER_CONFIG
        )

        self.developer.run.side_effect = (
            self.write_source(CORRECT_SOURCE)
        )

        self.revision_developer.run.side_effect = (
            self.write_source(CORRECT_SOURCE)
        )

        self.reviewer.review_workspace.return_value = (
            approved_review()
        )

        self.evaluator = Mock()

        self.evaluator.executor = SimpleNamespace(
            workspace=self.workspace,
            budget=self.budget
        )

        self.evaluator.evaluate.return_value = (
            make_evaluation()
        )

    def make_agent(self, config):

        agent = Mock()

        agent.config = config

        agent.workspace = self.workspace

        agent.runner = SimpleNamespace(
            budget=self.budget,
            tracker=self.tracker,
            tool_history=[],
            api_retry_history=[],
            api_retry_policy=None
        )

        return agent

    def write_source(self, source):

        def execute(**kwargs):

            self.workspace.write_file(
                "solution.py",
                source
            )

            return "Implementation updated."

        return execute

    def create_controller(
        self,
        recovery_policy=None
    ):

        return CollaborativeDevelopmentController(
            developer=self.developer,
            revision_developer=self.revision_developer,
            reviewer=self.reviewer,
            evaluator=self.evaluator,
            workspace=self.workspace,
            budget=self.budget,
            recovery_policy=recovery_policy
        )

    def run_with_recovery(
        self,
        max_review_retries=2
    ):

        controller = self.create_controller(
            recovery_policy=RecoveryPolicy(
                max_review_retries=max_review_retries
            )
        )

        return controller.run(
            objective=OBJECTIVE,
            suite=self.suite,
            allow_writes=True
        )

    def run_controller(self):

        return self.create_controller().run(
            objective=OBJECTIVE,
            suite=self.suite,
            allow_writes=True
        )

    def set_limits(self, **kwargs):

        self.budget.limits = DevelopmentLimits(
            **kwargs
        )

    def test_immediate_success(self):

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(result.status, "succeeded")

        self.assertEqual(result.attempt_count, 1)

        self.assertEqual(result.review_count, 1)

        self.assertEqual(result.review_revision_count, 0)

        self.assertEqual(result.acceptance_repair_count, 0)

        self.developer.run.assert_called_once_with(
            objective=OBJECTIVE,
            allow_writes=True
        )

        self.revision_developer.run.assert_not_called()

        self.evaluator.evaluate.assert_called_once()

    def test_review_based_revision(self):

        self.developer.run.side_effect = (
            self.write_source(DEFECTIVE_SOURCE)
        )

        self.reviewer.review_workspace.side_effect = [
            rejected_review(),
            approved_review()
        ]

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(result.attempt_count, 2)

        self.assertEqual(result.review_count, 2)

        self.assertEqual(result.review_revision_count, 1)

        self.assertEqual(
            result.attempts[1].action,
            "review_revision"
        )

        self.assertIsNone(
            result.attempts[0].acceptance
        )

        self.assertIsNotNone(
            result.attempts[1].revision_result
        )

        self.assertTrue(
            result.attempts[1]
            .revision_result.workspace_changed
        )

        revision_objective = (
            self.revision_developer.run
            .call_args.kwargs["objective"]
        )

        self.assertIn(
            OBJECTIVE,
            revision_objective
        )

        self.assertIn(
            "Handle empty lists explicitly.",
            revision_objective
        )

        self.evaluator.evaluate.assert_called_once()

    def test_acceptance_based_repair(self):

        def develop(**kwargs):

            source = (
                DEFECTIVE_SOURCE
                if self.developer.run.call_count == 1
                else CORRECT_SOURCE
            )

            return self.write_source(source)()

        self.developer.run.side_effect = develop

        self.evaluator.evaluate.side_effect = [
            make_evaluation(False),
            make_evaluation(True)
        ]

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(result.attempt_count, 2)

        self.assertEqual(result.review_count, 2)

        self.assertEqual(result.acceptance_repair_count, 1)

        self.assertEqual(
            result.attempts[1].action,
            "acceptance_repair"
        )

        self.assertFalse(
            result.attempts[0].acceptance.succeeded
        )

        repair_objective = (
            self.developer.run.call_args.kwargs["objective"]
        )

        self.assertIn(
            "Independent evaluation feedback",
            repair_objective
        )

        self.assertIn(
            OBJECTIVE,
            repair_objective
        )

        self.revision_developer.run.assert_not_called()

    def test_mixed_feedback_sources(self):

        self.reviewer.review_workspace.side_effect = [
            rejected_review(),
            approved_review(),
            approved_review()
        ]

        self.evaluator.evaluate.side_effect = [
            make_evaluation(False),
            make_evaluation(True)
        ]

        self.developer.run.side_effect = (
            self.write_source(DEFECTIVE_SOURCE)
        )

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            [
                attempt.action
                for attempt in result.attempts
            ],
            [
                "initial_development",
                "review_revision",
                "acceptance_repair"
            ]
        )

        self.assertEqual(result.review_count, 3)

        self.assertEqual(result.review_revision_count, 1)

        self.assertEqual(result.acceptance_repair_count, 1)

    def test_incomplete_review(self):

        self.reviewer.review_workspace.return_value = (
            incomplete_review()
        )

        result = self.run_controller()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "review_incomplete"
        )

        self.evaluator.evaluate.assert_not_called()

        self.revision_developer.run.assert_not_called()

    def test_attempt_limit(self):

        self.set_limits(max_attempts=1)

        self.reviewer.review_workspace.return_value = (
            rejected_review()
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "attempt_limit"
        )

        self.assertFalse(result.succeeded)

        self.assertEqual(result.attempt_count, 1)

        self.revision_developer.run.assert_not_called()

    def test_approval_cannot_override_failed_acceptance(self):

        self.set_limits(max_attempts=1)

        self.evaluator.evaluate.return_value = (
            make_evaluation(False)
        )

        result = self.run_controller()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "attempt_limit"
        )

        self.assertTrue(
            result.attempts[0]
            .review_record.review.approved
        )

        self.assertFalse(
            result.attempts[0].acceptance.succeeded
        )

    def test_unchanged_implementation_stalls(self):

        self.set_limits(
            max_attempts=5,
            max_unchanged_attempts=2
        )

        self.developer.run.side_effect = (
            self.write_source(DEFECTIVE_SOURCE)
        )

        self.revision_developer.run.side_effect = (
            self.write_source(DEFECTIVE_SOURCE)
        )

        self.reviewer.review_workspace.return_value = (
            rejected_review()
        )

        result = self.run_controller()

        self.assertEqual(result.status, "stalled")

        self.assertEqual(result.attempt_count, 3)

        self.assertFalse(result.succeeded)

    def test_alternating_implementations_stall(self):

        self.set_limits(
            max_attempts=6,
            max_unchanged_attempts=2
        )

        source_a = DEFECTIVE_SOURCE

        source_b = (
            DEFECTIVE_SOURCE
            + "\n# Alternative implementation\n"
        )

        self.developer.run.side_effect = (
            self.write_source(source_a)
        )

        def revise(**kwargs):

            source = (
                source_b
                if self.revision_developer.run.call_count % 2
                else source_a
            )

            return self.write_source(source)()

        self.revision_developer.run.side_effect = revise

        self.reviewer.review_workspace.return_value = (
            rejected_review()
        )

        result = self.run_controller()

        self.assertEqual(result.status, "stalled")

        self.assertEqual(result.attempt_count, 4)

    def test_api_budget_exhausted(self):

        self.set_limits(max_api_requests=1)

        def develop(**kwargs):

            self.budget.before_api_request()

            return self.write_source(CORRECT_SOURCE)()

        def review(**kwargs):

            self.budget.before_api_request()

            return approved_review()

        self.developer.run.side_effect = develop

        self.reviewer.review_workspace.side_effect = review

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertEqual(result.api_requests, 1)

        self.assertFalse(result.succeeded)

        self.evaluator.evaluate.assert_not_called()

    def test_insufficient_acceptance_capacity(self):

        self.set_limits(max_executions=1)

        self.budget.before_execution()

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertEqual(result.attempt_count, 0)

        self.developer.run.assert_not_called()

    def test_invalid_review_output(self):

        self.reviewer.review_workspace.side_effect = (
            InvalidReviewOutput("Invalid review.")
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.assertFalse(result.succeeded)

        self.evaluator.evaluate.assert_not_called()

    def test_reviewer_step_limit(self):

        self.reviewer.review_workspace.side_effect = (
            AgentStepLimitExceeded("Reviewer step limit.")
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.evaluator.evaluate.assert_not_called()

    def test_developer_step_limit_reviews_partial_source(self):

        def develop(**kwargs):

            self.workspace.write_file(
                "solution.py",
                CORRECT_SOURCE
            )

            raise AgentStepLimitExceeded(
                "Developer step limit."
            )

        self.developer.run.side_effect = develop

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertTrue(
            result.attempts[0].agent_step_limit_reached
        )

    def test_workspace_changes_during_review(self):

        def review(**kwargs):

            self.workspace.write_file(
                "solution.py",
                DEFECTIVE_SOURCE
            )

            return approved_review()

        self.reviewer.review_workspace.side_effect = review

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.evaluator.evaluate.assert_not_called()

    def test_workspace_changes_during_acceptance(self):

        def evaluate(suite):

            self.workspace.write_file(
                "solution.py",
                DEFECTIVE_SOURCE
            )

            return make_evaluation()

        self.evaluator.evaluate.side_effect = evaluate

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.assertFalse(result.succeeded)

    def test_inconsistent_acceptance_result(self):

        evaluation = make_evaluation(False)

        evaluation.status = "passed"

        self.evaluator.evaluate.return_value = evaluation

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.assertFalse(result.succeeded)

    def test_workspace_mismatch(self):

        self.reviewer.workspace = WorkspaceManager(
            self.root / "other"
        )

        with self.assertRaises(WorkspaceMismatchError):

            self.create_controller()

    def test_budget_mismatch(self):

        self.reviewer.runner.budget = TaskBudget(
            limits=DevelopmentLimits(),
            tracker=self.tracker
        )

        with self.assertRaises(ValueError):

            self.create_controller()

    def test_write_authorization_required(self):

        controller = self.create_controller()

        with self.assertRaises(PermissionError):

            controller.run(
                objective=OBJECTIVE,
                suite=self.suite
            )

        self.developer.run.assert_not_called()

    def test_controller_is_single_use(self):

        controller = self.create_controller()

        controller.run(
            objective=OBJECTIVE,
            suite=self.suite,
            allow_writes=True
        )

        with self.assertRaises(RuntimeError):

            controller.run(
                objective=OBJECTIVE,
                suite=self.suite,
                allow_writes=True
            )

    def test_result_serialization_and_integrity(self):

        result = self.run_controller()

        restored = CollaborativeResult.model_validate_json(
            result.model_dump_json()
        )

        self.assertEqual(result, restored)

        self.assertTrue(restored.succeeded)

        restored.final_workspace_digest = "a" * 64

        self.assertFalse(restored.succeeded)

    def test_resource_accounting(self):

        def develop(**kwargs):

            self.budget.before_api_request()

            self.tracker.record(
                model=MODEL,
                input_tokens=100,
                output_tokens=50,
                agent_name="backend_developer"
            )

            return self.write_source(CORRECT_SOURCE)()

        def review(**kwargs):

            self.budget.before_api_request()

            self.tracker.record(
                model=MODEL,
                input_tokens=200,
                output_tokens=75,
                agent_name="code_reviewer"
            )

            self.reviewer.runner.tool_history.append({
                "name": "read_file",
                "call_id": "call_test",
                "success": True,
                "path": "solution.py"
            })

            return approved_review()

        def evaluate(suite):

            self.budget.before_execution()

            return make_evaluation()

        self.developer.run.side_effect = develop

        self.reviewer.review_workspace.side_effect = review

        self.evaluator.evaluate.side_effect = evaluate

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(result.api_requests, 2)

        self.assertEqual(result.executions, 1)

        self.assertEqual(result.input_tokens, 300)

        self.assertEqual(result.output_tokens, 125)

        self.assertGreater(
            result.estimated_cost_usd,
            0
        )

        attempt = result.attempts[0]

        self.assertEqual(attempt.api_requests, 2)

        self.assertEqual(attempt.executions, 1)

        self.assertEqual(
            attempt.reviewer_tool_history[0]["path"],
            "solution.py"
        )

        # Recorded history must not depend on
        # the runner's mutable history list.

        self.reviewer.runner.tool_history.clear()

        self.assertEqual(
            len(attempt.reviewer_tool_history),
            1
        )


    def test_recover_from_incomplete_review(self):

        self.reviewer.review_workspace.side_effect = [
            incomplete_review(),
            approved_review()
        ]

        result = self.run_with_recovery()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.attempt_count,
            1
        )

        self.assertEqual(
            result.review_invocation_count,
            2
        )

        self.assertEqual(
            result.review_retry_count,
            1
        )

        self.assertEqual(
            [
                invocation.outcome
                for invocation in
                result.attempts[0].review_invocations
            ],
            [
                "incomplete",
                "approved"
            ]
        )

        self.developer.run.assert_called_once()

        self.revision_developer.run.assert_not_called()

        self.evaluator.evaluate.assert_called_once()

    def test_recover_from_invalid_review_output(self):

        self.reviewer.review_workspace.side_effect = [
            InvalidReviewOutput("Malformed review."),
            approved_review()
        ]

        result = self.run_with_recovery()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.review_retry_count,
            1
        )

        failed_invocation = (
            result.attempts[0]
            .review_invocations[0]
        )

        self.assertEqual(
            failed_invocation.error,
            "InvalidReviewOutput"
        )

        self.assertIsNone(
            failed_invocation.review_record
        )

    def test_recover_from_reviewer_step_limit(self):

        self.reviewer.review_workspace.side_effect = [
            AgentStepLimitExceeded(
                "Review step allowance exhausted."
            ),
            approved_review()
        ]

        result = self.run_with_recovery()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.review_invocation_count,
            2
        )

        self.assertEqual(
            result.attempts[0]
            .review_invocations[0].error,
            "AgentStepLimitExceeded"
        )

    def test_incomplete_review_recovery_exhaustion(self):

        self.reviewer.review_workspace.return_value = (
            incomplete_review()
        )

        result = self.run_with_recovery(
            max_review_retries=2
        )

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "review_incomplete"
        )

        self.assertEqual(
            result.review_invocation_count,
            3
        )

        self.evaluator.evaluate.assert_not_called()

        self.revision_developer.run.assert_not_called()

    def test_invalid_review_recovery_exhaustion(self):

        self.reviewer.review_workspace.side_effect = (
            InvalidReviewOutput(
                "Persistent invalid response."
            )
        )

        result = self.run_with_recovery(
            max_review_retries=1
        )

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.assertEqual(
            result.review_invocation_count,
            2
        )

        self.evaluator.evaluate.assert_not_called()

    def test_permanent_review_error_is_not_retried(self):

        self.reviewer.review_workspace.side_effect = (
            OpenAIError(
                "Nonrecoverable API failure."
            )
        )

        result = self.run_with_recovery()

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.assertEqual(
            result.review_invocation_count,
            1
        )

        self.reviewer.review_workspace.assert_called_once()

    def test_api_budget_exhaustion_during_recovery(self):

        self.set_limits(
            max_api_requests=1
        )

        def review(**kwargs):

            self.budget.before_api_request()

            return incomplete_review()

        self.reviewer.review_workspace.side_effect = (
            review
        )

        result = self.run_with_recovery()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertEqual(
            result.api_requests,
            1
        )

        self.assertEqual(
            result.review_invocation_count,
            1
        )

        self.evaluator.evaluate.assert_not_called()

    def test_workspace_changes_during_failed_review(self):

        def failed_review(**kwargs):

            self.workspace.write_file(
                "solution.py",
                DEFECTIVE_SOURCE
            )

            raise InvalidReviewOutput(
                "Review interrupted."
            )

        self.reviewer.review_workspace.side_effect = (
            failed_review
        )

        result = self.run_with_recovery()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.assertEqual(
            result.review_invocation_count,
            1
        )

        self.assertEqual(
            result.attempts[0]
            .review_invocations[0].error,
            "StaleReviewError"
        )

        self.evaluator.evaluate.assert_not_called()

    def test_interrupted_developer_is_not_restarted(self):

        def interrupted_developer(**kwargs):

            self.workspace.write_file(
                "solution.py",
                DEFECTIVE_SOURCE
            )

            self.developer.runner.tool_history.append({
                "name": "write_file",
                "success": True,
                "path": "solution.py"
            })

            self.developer.runner.api_retry_history.append({
                "error_type": "APIConnectionError",
                "retry_scheduled": False
            })

            raise OpenAIError(
                "Request recovery exhausted."
            )

        self.developer.run.side_effect = (
            interrupted_developer
        )

        result = self.run_with_recovery()

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.assertFalse(result.succeeded)

        self.developer.run.assert_called_once()

        self.reviewer.review_workspace.assert_not_called()

        self.evaluator.evaluate.assert_not_called()

        attempt = result.attempts[0]

        self.assertEqual(
            attempt.workspace_digest,
            workspace_digest(self.workspace)
        )

        self.assertEqual(
            len(attempt.developer_tool_history),
            1
        )

        self.assertEqual(
            result.api_failure_count,
            1
        )

        self.assertTrue(
            self.workspace
            .root.joinpath("solution.py")
            .exists()
        )

    def test_acceptance_infrastructure_failure_is_not_retried(self):

        self.evaluator.evaluate.side_effect = (
            InfrastructureFailure(
                "Docker infrastructure unavailable."
            )
        )

        result = self.run_with_recovery()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.assertFalse(result.succeeded)

        self.evaluator.evaluate.assert_called_once()

        self.revision_developer.run.assert_not_called()

        self.developer.run.assert_called_once()

    def test_duration_exhaustion_during_recovery(self):

        self.set_limits(
            max_duration_seconds=10
        )

        def review(**kwargs):

            self.budget._clock = (
                lambda: self.budget._started + 11
            )

            return incomplete_review()

        self.reviewer.review_workspace.side_effect = (
            review
        )

        result = self.run_with_recovery()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertFalse(result.succeeded)

        self.reviewer.review_workspace.assert_called_once()

    def test_cost_exhaustion_during_recovery(self):

        self.set_limits(
            max_estimated_cost_usd=0.000001
        )

        def review(**kwargs):

            self.tracker.record(
                model=MODEL,
                input_tokens=10000,
                output_tokens=10000,
                agent_name="code_reviewer"
            )

            return incomplete_review()

        self.reviewer.review_workspace.side_effect = (
            review
        )

        result = self.run_with_recovery()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertFalse(result.succeeded)

        self.reviewer.review_workspace.assert_called_once()

    def test_acceptance_repair_does_not_expose_hidden_cases(self):

        self.set_limits(
            max_attempts=2
        )

        suite_data = self.suite.model_dump()

        suite_data["cases"][0].update({
            "id": "SECRET_CASE_IDENTIFIER",
            "args": ["SECRET_INPUT"],
            "expected": "SECRET_EXPECTED"
        })

        self.suite = AcceptanceSuite.model_validate(
            suite_data
        )

        evaluation = make_evaluation(False)

        evaluation.results[0].case_id = (
            "SECRET_CASE_IDENTIFIER"
        )

        evaluation.results[0].actual = (
            "SECRET_ACTUAL"
        )

        evaluation.results[0].execution.stdout = (
            "SECRET_EXECUTION_OUTPUT"
        )

        self.evaluator.evaluate.return_value = (
            evaluation
        )

        result = self.run_with_recovery()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            self.developer.run.call_count,
            2
        )

        repair_objective = (
            self.developer.run.call_args
            .kwargs["objective"]
        )

        for secret in (
            "SECRET_CASE_IDENTIFIER",
            "SECRET_INPUT",
            "SECRET_EXPECTED",
            "SECRET_ACTUAL",
            "SECRET_EXECUTION_OUTPUT"
        ):

            self.assertNotIn(
                secret,
                repair_objective
            )

        self.assertIn(
            "Independent evaluation feedback",
            repair_objective
        )


if __name__ == "__main__":

    unittest.main()