import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from benchmarks.models import (
    BenchmarkCondition,
    TrialResult
)

from benchmarks.runner import (
    BenchmarkRunner,
    build_trial_schedule,
    validate_held_out_evaluation
)

from benchmarks.task_catalog import (
    make_task
)

from core.usage_tracker import (
    UsageTracker
)

from sandbox.workspace_manager import (
    WorkspaceManager
)

from sandbox.docker_executor import (
    ExecutionResult,
    InfrastructureFailure
)

from evaluation.acceptance_evaluator import (
    AcceptanceEvaluation,
    AcceptanceCaseResult
)

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget
)

from orchestration.development_models import (
    DevelopmentResult
)

from orchestration.development_controller import (
    workspace_digest
)


class TestBenchmarkRunner(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.root = Path(
            self.directory.name
        )

        self.task = make_task(
            task_id="identity",
            difficulty="easy",
            function="identity",
            requirements="Return the argument unchanged.",
            development_cases=[
                ([1], 1)
            ],
            held_out_cases=[
                ([987654321], 987654321)
            ]
        )

        self.condition = BenchmarkCondition(
            name="single_attempt",
            max_attempts=1
        )

        self.spec = build_trial_schedule(
            [self.task],
            [self.condition],
            repetitions=1
        )[0]

        self.runner = BenchmarkRunner(
            client=Mock(),
            model="test-model",
            output_directory=self.root / "experiment"
        )

        self.workspace = WorkspaceManager(
            self.root / "source"
        )

        self.workspace.write_file(
            "solution.py",
            "def identity(n): return n"
        )

        self.tracker = UsageTracker()

        self.budget = TaskBudget(
            DevelopmentLimits(),
            self.tracker
        )

        self.executor = Mock()

        self.executor.budget = self.budget

        self.executor.workspace = self.workspace

        self.evaluator = Mock()

    def evaluation(self, passed=True):

        suite = self.task.held_out_suite

        return AcceptanceEvaluation(
            task_id=suite.task_id,

            status=(
                "passed" if passed else "failed"
            ),

            total_cases=1,

            passed_cases=1 if passed else 0,

            results=[
                AcceptanceCaseResult(
                    case_id=suite.cases[0].id,

                    status=(
                        "passed" if passed else "failed"
                    ),

                    actual=(
                        987654321 if passed else 0
                    ),

                    execution=ExecutionResult(
                        status="completed",
                        exit_code=0,
                        stdout="",
                        stderr="",
                        duration_seconds=0.01
                    )
                )
            ]
        )

    def development(
        self,
        status="attempt_limit",
        workspace=None
    ):

        workspace = (
            workspace or self.workspace
        )

        return DevelopmentResult(
            task_id=(
                self.task.development_suite.task_id
            ),

            objective=self.task.objective,

            status=status,

            reason="Development ended.",

            attempts=[],

            api_requests=1,

            executions=1,

            input_tokens=100,

            output_tokens=50,

            estimated_cost_usd=0.001,

            duration_seconds=1.0,

            final_workspace_digest=workspace_digest(
                workspace
            )
        )

    def trial_result(self):

        return TrialResult(
            spec=self.spec,

            difficulty=self.task.difficulty,

            model="test-model",

            status="not_evaluated",

            development=self.development(),

            workspace_path=str(
                self.workspace.root
            )
        )

    def test_valid_held_out_result(self):

        validate_held_out_evaluation(
            self.evaluation(),
            self.task.held_out_suite
        )

    def test_inconsistent_case_count_rejected(self):

        evaluation = self.evaluation()

        evaluation.passed_cases = 0

        with self.assertRaises(
            InfrastructureFailure
        ):

            validate_held_out_evaluation(
                evaluation,
                self.task.held_out_suite
            )

    def test_incomplete_evaluation_rejected(self):

        evaluation = self.evaluation()

        evaluation.status = "incomplete"

        with self.assertRaises(
            InfrastructureFailure
        ):

            validate_held_out_evaluation(
                evaluation,
                self.task.held_out_suite
            )

    def test_held_out_success_after_development_failure(self):

        result = self.trial_result()

        self.evaluator.evaluate.return_value = (
            self.evaluation()
        )

        self.runner.evaluate_final_workspace(
            result,
            self.task,
            self.workspace,
            self.executor,
            self.evaluator
        )

        self.assertTrue(result.succeeded)

        self.assertFalse(
            result.development_succeeded
        )

    def test_evaluation_budget_is_separate(self):

        result = self.trial_result()

        def evaluate(suite):

            self.assertIsNot(
                self.executor.budget,
                self.budget
            )

            self.executor.budget.before_execution()

            return self.evaluation()

        self.evaluator.evaluate.side_effect = (
            evaluate
        )

        self.runner.evaluate_final_workspace(
            result,
            self.task,
            self.workspace,
            self.executor,
            self.evaluator
        )

        self.assertEqual(
            result.evaluation_executions,
            1
        )

        self.assertEqual(
            self.budget.executions,
            0
        )

        self.assertIs(
            self.executor.budget,
            self.budget
        )

    def test_budget_restored_after_failure(self):

        result = self.trial_result()

        self.evaluator.evaluate.side_effect = (
            InfrastructureFailure(
                "Docker failed."
            )
        )

        with self.assertRaises(
            InfrastructureFailure
        ):

            self.runner.evaluate_final_workspace(
                result,
                self.task,
                self.workspace,
                self.executor,
                self.evaluator
            )

        self.assertIs(
            self.executor.budget,
            self.budget
        )

    def test_changed_workspace_prevents_evaluation(self):

        result = self.trial_result()

        self.workspace.write_file(
            "solution.py",
            "def identity(n): return 0"
        )

        with self.assertRaises(
            InfrastructureFailure
        ):

            self.runner.evaluate_final_workspace(
                result,
                self.task,
                self.workspace,
                self.executor,
                self.evaluator
            )

        self.evaluator.evaluate.assert_not_called()

    def test_workspace_mutation_during_evaluation(self):

        result = self.trial_result()

        def evaluate(suite):

            self.workspace.write_file(
                "solution.py",
                "def identity(n): return -1"
            )

            return self.evaluation()

        self.evaluator.evaluate.side_effect = (
            evaluate
        )

        with self.assertRaises(
            InfrastructureFailure
        ):

            self.runner.evaluate_final_workspace(
                result,
                self.task,
                self.workspace,
                self.executor,
                self.evaluator
            )

    def test_held_out_failure(self):

        result = self.trial_result()

        self.evaluator.evaluate.return_value = (
            self.evaluation(False)
        )

        self.runner.evaluate_final_workspace(
            result,
            self.task,
            self.workspace,
            self.executor,
            self.evaluator
        )

        self.assertEqual(
            result.status,
            "failed"
        )

        self.assertFalse(
            result.succeeded
        )

    def test_evaluation_execution_budget_exhaustion(self):

        result = self.trial_result()

        def evaluate(suite):

            self.executor.budget.before_execution()

            self.executor.budget.before_execution()

        self.evaluator.evaluate.side_effect = (
            evaluate
        )

        self.runner.evaluate_final_workspace(
            result,
            self.task,
            self.workspace,
            self.executor,
            self.evaluator
        )

        self.assertEqual(
            result.status,
            "not_evaluated"
        )

        self.assertEqual(
            result.evaluation_executions,
            1
        )

    @patch("benchmarks.runner.DevelopmentController")
    @patch("benchmarks.runner.create_backend_developer")
    @patch("benchmarks.runner.DockerExecutor")
    @patch("benchmarks.runner.AcceptanceEvaluator")
    def test_controller_receives_only_development_suite(
        self,
        evaluator_class,
        executor_class,
        developer_factory,
        controller_class
    ):

        controller = (
            controller_class.return_value
        )

        controller.run.return_value = (
            self.development(
                status="infrastructure_error"
            )
        )

        result = self.runner.run_trial(
            self.spec,
            self.task
        )

        arguments = (
            controller.run.call_args.kwargs
        )

        self.assertEqual(
            arguments["objective"],
            self.task.objective
        )

        self.assertEqual(
            arguments["suite"],
            self.task.development_suite
        )

        self.assertNotIn(
            "987654321",
            arguments["objective"]
        )

        self.assertEqual(
            result.status,
            "infrastructure_error"
        )

        evaluator_class.return_value.evaluate.assert_not_called()

        report = (
            self.runner.output_directory
            / self.spec.trial_id
            / "trial_result.json"
        )

        self.assertTrue(report.exists())

    def test_existing_trial_directory_rejected(self):

        path = (
            self.runner.output_directory
            / self.spec.trial_id
        )

        path.mkdir()

        with self.assertRaises(FileExistsError):

            self.runner.run_trial(
                self.spec,
                self.task
            )


if __name__ == "__main__":

    unittest.main()