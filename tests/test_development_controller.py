import unittest

from dataclasses import replace

from tempfile import TemporaryDirectory
from unittest.mock import Mock

from agents.agent_runner import (
    AgentStepLimitExceeded
)

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    ExecutionResult,
    InfrastructureFailure
)

from evaluation.acceptance_evaluator import (
    AcceptanceCase,
    AcceptanceSuite,
    AcceptanceCaseResult,
    AcceptanceEvaluation
)

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget
)

from orchestration.development_controller import (
    DevelopmentController,
    workspace_digest,
    build_repair_objective
)


class TestDevelopmentController(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.workspace = WorkspaceManager(
            self.directory.name
        )

        self.tracker = UsageTracker()

        self.limits = DevelopmentLimits(
            max_attempts=4,
            max_api_requests=20,
            max_estimated_cost_usd=1,
            max_executions=20,
            max_duration_seconds=300,
            max_unchanged_attempts=2
        )

        self.suite = AcceptanceSuite(
            task_id="addition",
            module="solution",
            function="add",
            cases=[
                AcceptanceCase(
                    id="private_case",
                    args=[123, 456],
                    expected=579
                )
            ]
        )

        self.objective = (
            "Implement an integer addition function."
        )

        self.developer = Mock()

        self.evaluator = Mock()

        self.configure_controller()


    def configure_controller(self, limits=None):

        self.budget = TaskBudget(
            limits=limits or self.limits,
            tracker=self.tracker
        )

        self.developer.runner.budget = (
            self.budget
        )

        self.developer.runner.tracker = (
            self.tracker
        )

        self.evaluator.executor.workspace = (
            self.workspace
        )

        self.evaluator.executor.budget = (
            self.budget
        )

        self.controller = DevelopmentController(
            developer=self.developer,
            evaluator=self.evaluator,
            workspace=self.workspace,
            budget=self.budget
        )


    def make_evaluation(self, passed):

        status = "passed" if passed else "failed"

        execution = ExecutionResult(
            status="completed",
            exit_code=0,
            stdout="",
            stderr="",
            duration_seconds=0.01
        )

        return AcceptanceEvaluation(
            task_id="addition",
            status=status,
            total_cases=1,
            passed_cases=1 if passed else 0,
            results=[
                AcceptanceCaseResult(
                    case_id="private_case",
                    status=status,
                    actual=579 if passed else -333,
                    execution=execution
                )
            ]
        )


    def develop(self, content):

        def action(**kwargs):

            self.budget.before_api_request()

            self.tracker.record(
                model="gpt-6-luna",
                input_tokens=100,
                output_tokens=50,
                agent_name="backend_developer"
            )

            self.workspace.write_file(
                "solution.py",
                content
            )

            return "Development completed."

        return action


    def evaluate(self, passed):

        def action(suite):

            self.budget.before_execution()

            return self.make_evaluation(passed)

        return action


    def run_controller(self):

        return self.controller.run(
            objective=self.objective,
            suite=self.suite,
            allow_writes=True
        )


    def test_requires_explicit_authorization(self):

        with self.assertRaises(PermissionError):

            self.controller.run(
                objective=self.objective,
                suite=self.suite
            )

        self.developer.run.assert_not_called()

        self.evaluator.evaluate.assert_not_called()


    def test_rejects_empty_objective(self):

        with self.assertRaises(ValueError):

            self.controller.run(
                objective=" ",
                suite=self.suite,
                allow_writes=True
            )


    def test_controller_is_single_use(self):

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a+b"
            )
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(True)
        )

        self.run_controller()

        with self.assertRaises(RuntimeError):

            self.run_controller()


    def test_successful_first_attempt(self):

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a+b"
            )
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(True)
        )

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.attempt_count,
            1
        )

        self.assertEqual(
            result.status,
            "succeeded"
        )

        self.assertEqual(
            result.api_requests,
            1
        )

        self.assertEqual(
            result.executions,
            1
        )


    def test_failed_attempt_then_successful_repair(self):

        development_actions = iter([
            self.develop(
                "def add(a,b): return a-b"
            ),
            self.develop(
                "def add(a,b): return a+b"
            )
        ])

        evaluation_actions = iter([
            self.evaluate(False),
            self.evaluate(True)
        ])

        self.developer.run.side_effect = (
            lambda **kwargs:
            next(development_actions)(**kwargs)
        )

        self.evaluator.evaluate.side_effect = (
            lambda suite:
            next(evaluation_actions)(suite)
        )

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.attempt_count,
            2
        )

        self.assertEqual(
            result.attempts[0].acceptance.status,
            "failed"
        )

        self.assertEqual(
            result.attempts[1].acceptance.status,
            "passed"
        )

        self.assertNotEqual(
            result.attempts[0].workspace_digest,
            result.attempts[1].workspace_digest
        )

        self.assertEqual(
            result.input_tokens,
            200
        )

        self.assertEqual(
            result.output_tokens,
            100
        )


    def test_repair_feedback_preserves_private_cases(self):

        feedback = build_repair_objective(
            objective=self.objective,
            evaluation=self.make_evaluation(False),
            attempt_number=2
        )

        self.assertIn(
            self.objective,
            feedback
        )

        self.assertIn(
            "Cases passed: 0",
            feedback
        )

        self.assertNotIn(
            "private_case",
            feedback
        )

        self.assertNotIn("579", feedback)

        self.assertNotIn("-333", feedback)

        self.assertNotIn("123", feedback)

        self.assertNotIn("456", feedback)


    def test_model_claim_does_not_establish_success(self):

        self.configure_controller(
            replace(
                self.limits,
                max_attempts=1
            )
        )

        self.developer.run.return_value = (
            "All tests passed. Task complete."
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(False)
        )

        result = self.run_controller()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "attempt_limit"
        )


    def test_attempt_limit(self):

        self.configure_controller(
            replace(
                self.limits,
                max_attempts=2
            )
        )

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a-b"
            )
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(False)
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "attempt_limit"
        )

        self.assertEqual(
            result.attempt_count,
            2
        )


    def test_repeated_failed_workspace_stalls(self):

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a-b"
            )
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(False)
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "stalled"
        )

        self.assertEqual(
            result.attempt_count,
            3
        )


    def test_agent_step_limit_still_evaluates(self):

        def action(**kwargs):

            self.budget.before_api_request()

            self.workspace.write_file(
                "solution.py",
                "def add(a,b): return a+b"
            )

            raise AgentStepLimitExceeded(
                "Step limit."
            )

        self.developer.run.side_effect = action

        self.evaluator.evaluate.side_effect = (
            self.evaluate(True)
        )

        result = self.run_controller()

        self.assertTrue(result.succeeded)

        self.assertTrue(
            result.attempts[0]
            .agent_step_limit_reached
        )


    def test_infrastructure_error_stops_immediately(self):

        self.developer.run.side_effect = (
            InfrastructureFailure(
                "Docker unavailable."
            )
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.developer.run.assert_called_once()

        self.evaluator.evaluate.assert_not_called()


    def test_incomplete_acceptance_stops_task(self):

        self.developer.run.return_value = "Done."

        evaluation = AcceptanceEvaluation(
            task_id="addition",
            status="incomplete",
            total_cases=1,
            passed_cases=0,
            results=[]
        )

        self.evaluator.evaluate.return_value = (
            evaluation
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        self.developer.run.assert_called_once()


    def test_generic_agent_error_stops_task(self):

        self.developer.run.side_effect = RuntimeError(
            "Unexpected response."
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "agent_error"
        )

        self.evaluator.evaluate.assert_not_called()


    def test_budget_exhausted_inside_agent(self):

        self.configure_controller(
            replace(
                self.limits,
                max_api_requests=1
            )
        )

        def action(**kwargs):

            self.budget.before_api_request()

            self.budget.before_api_request()

        self.developer.run.side_effect = action

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertEqual(
            result.api_requests,
            1
        )

        self.evaluator.evaluate.assert_not_called()


    def test_request_limit_prevents_additional_attempt(self):

        self.configure_controller(
            replace(
                self.limits,
                max_api_requests=1
            )
        )

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a-b"
            )
        )

        self.evaluator.evaluate.side_effect = (
            self.evaluate(False)
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.assertEqual(
            result.attempt_count,
            1
        )

        self.evaluator.evaluate.assert_called_once()


    def test_insufficient_acceptance_execution_budget(self):

        self.configure_controller(
            replace(
                self.limits,
                max_executions=1
            )
        )

        def action(**kwargs):

            self.budget.before_execution()

            return "Development completed."

        self.developer.run.side_effect = action

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "budget_exhausted"
        )

        self.evaluator.evaluate.assert_not_called()


    def test_workspace_change_during_evaluation(self):

        self.developer.run.side_effect = (
            self.develop(
                "def add(a,b): return a+b"
            )
        )

        def action(suite):

            self.budget.before_execution()

            self.workspace.write_file(
                "solution.py",
                "def add(a,b): return 0"
            )

            return self.make_evaluation(True)

        self.evaluator.evaluate.side_effect = action

        result = self.run_controller()

        self.assertFalse(result.succeeded)

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )


    def test_inconsistent_acceptance_result_rejected(self):

        self.developer.run.return_value = "Done."

        evaluation = self.make_evaluation(True)

        evaluation.passed_cases = 0

        self.evaluator.evaluate.return_value = (
            evaluation
        )

        result = self.run_controller()

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )


    def test_workspace_digest_changes_with_source(self):

        initial = workspace_digest(
            self.workspace
        )

        self.workspace.write_file(
            "solution.py",
            "x = 1"
        )

        second = workspace_digest(
            self.workspace
        )

        self.workspace.write_file(
            "solution.py",
            "x = 2"
        )

        third = workspace_digest(
            self.workspace
        )

        self.assertNotEqual(initial, second)

        self.assertNotEqual(second, third)


    def test_digest_is_independent_of_insertion_order(self):

        self.workspace.write_file(
            "a.py",
            "a = 1"
        )

        self.workspace.write_file(
            "b.py",
            "b = 2"
        )

        digest = workspace_digest(
            self.workspace
        )

        another_directory = TemporaryDirectory()

        self.addCleanup(
            another_directory.cleanup
        )

        another_workspace = WorkspaceManager(
            another_directory.name
        )

        another_workspace.write_file(
            "b.py",
            "b = 2"
        )

        another_workspace.write_file(
            "a.py",
            "a = 1"
        )

        self.assertEqual(
            digest,
            workspace_digest(another_workspace)
        )


if __name__ == "__main__":

    unittest.main()