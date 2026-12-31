import unittest

from benchmarks.models import (
    BenchmarkCondition,
    TrialSpec,
    TrialResult
)

from benchmarks.statistics import (
    ratio,
    summarize_condition,
    summarize_results
)

from orchestration.development_models import (
    DevelopmentAttempt,
    DevelopmentResult
)

from evaluation.acceptance_evaluator import (
    AcceptanceEvaluation,
    AcceptanceCaseResult
)

from sandbox.docker_executor import (
    ExecutionResult
)


class TestBenchmarkStatistics(unittest.TestCase):

    def setUp(self):

        self.condition = BenchmarkCondition(
            name="autonomous_repair",
            max_attempts=4
        )

        self.counter = 0

    def evaluation(
        self,
        passed,
        total=2
    ):

        results = []

        for index in range(total):

            results.append(
                AcceptanceCaseResult(
                    case_id=str(index),

                    status=(
                        "passed"
                        if index < passed
                        else "failed"
                    ),

                    actual=None,

                    execution=ExecutionResult(
                        status="completed",
                        exit_code=0,
                        stdout="",
                        stderr="",
                        duration_seconds=0.01
                    )
                )
            )

        return AcceptanceEvaluation(
            task_id="example",

            status=(
                "passed"
                if passed == total
                else "failed"
            ),

            total_cases=total,

            passed_cases=passed,

            results=results
        )

    def make_trial(
        self,
        status,
        cost=0.002,
        duration=10.0,
        recovered=False
    ):

        self.counter += 1

        spec = TrialSpec(
            trial_id=f"trial_{self.counter}",
            task_id="example",
            condition=self.condition,
            repetition=self.counter
        )

        successful = status == "passed"

        attempts = []

        if recovered:

            attempts.append(
                DevelopmentAttempt(
                    number=1,
                    acceptance=self.evaluation(1),
                    workspace_digest="initial"
                )
            )

        attempts.append(
            DevelopmentAttempt(
                number=len(attempts) + 1,

                acceptance=self.evaluation(
                    2 if successful else 1
                ),

                workspace_digest="final"
            )
        )

        development = DevelopmentResult(
            task_id="example",

            objective="Example objective.",

            status=(
                "succeeded"
                if successful
                else "attempt_limit"
            ),

            reason="Example result.",

            attempts=attempts,

            api_requests=5,

            executions=8,

            input_tokens=1000,

            output_tokens=200,

            estimated_cost_usd=cost,

            duration_seconds=duration - 2,

            final_workspace_digest="final"
        )

        held_out = None

        if status in ("passed", "failed"):

            held_out = self.evaluation(
                2 if successful else 1
            )

        return TrialResult(
            spec=spec,

            difficulty="easy",

            model="test-model",

            status=status,

            development=development,

            held_out=held_out,

            evaluation_executions=2,

            evaluation_seconds=2.0,

            duration_seconds=duration,

            workspace_path="/example"
        )

    def test_ratio_with_zero_denominator(self):

        self.assertIsNone(
            ratio(0, 0)
        )

    def test_task_success_rate(self):

        results = [
            self.make_trial("passed"),
            self.make_trial("passed"),
            self.make_trial("failed"),
            self.make_trial("not_evaluated")
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertEqual(
            summary.task_success_rate,
            0.5
        )

    def test_evaluation_coverage(self):

        results = [
            self.make_trial("passed"),
            self.make_trial("failed"),
            self.make_trial("not_evaluated"),
            self.make_trial("infrastructure_error")
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertEqual(
            summary.evaluation_coverage,
            0.5
        )

        self.assertEqual(
            summary.unevaluated_trials,
            2
        )

        self.assertEqual(
            summary.infrastructure_errors,
            1
        )

    def test_case_pass_rate(self):

        results = [
            self.make_trial("passed"),
            self.make_trial("failed")
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertEqual(
            summary.held_out_cases_passed,
            3
        )

        self.assertEqual(
            summary.held_out_cases_evaluated,
            4
        )

        self.assertEqual(
            summary.held_out_case_pass_rate,
            0.75
        )

    def test_cost_per_success_includes_failures(self):

        results = [
            self.make_trial(
                "passed",
                cost=0.002
            ),

            self.make_trial(
                "failed",
                cost=0.004
            )
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertAlmostEqual(
            summary.cost_per_success_usd,
            0.006
        )

    def test_no_success_has_undefined_cost_per_success(self):

        summary = summarize_condition(
            self.condition.name,
            [
                self.make_trial("failed")
            ]
        )

        self.assertIsNone(
            summary.cost_per_success_usd
        )

    def test_no_evaluation_has_undefined_case_rate(self):

        summary = summarize_condition(
            self.condition.name,
            [
                self.make_trial("not_evaluated")
            ]
        )

        self.assertIsNone(
            summary.held_out_case_pass_rate
        )

    def test_mean_and_median_duration(self):

        results = [
            self.make_trial(
                "passed",
                duration=10
            ),

            self.make_trial(
                "passed",
                duration=20
            ),

            self.make_trial(
                "passed",
                duration=90
            )
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertEqual(
            summary.mean_duration_seconds,
            40
        )

        self.assertEqual(
            summary.median_duration_seconds,
            20
        )

    def test_recovery_rate(self):

        results = [
            self.make_trial(
                "passed",
                recovered=True
            ),

            self.make_trial("failed")
        ]

        summary = summarize_condition(
            self.condition.name,
            results
        )

        self.assertEqual(
            summary.initial_failed_trials,
            2
        )

        self.assertEqual(
            summary.recovered_trials,
            1
        )

        self.assertEqual(
            summary.recovery_rate,
            0.5
        )

    def test_no_initial_failure_has_undefined_recovery(self):

        summary = summarize_condition(
            self.condition.name,
            [
                self.make_trial("passed")
            ]
        )

        self.assertIsNone(
            summary.recovery_rate
        )

    def test_sandbox_executions_include_evaluation(self):

        summary = summarize_condition(
            self.condition.name,
            [
                self.make_trial("passed")
            ]
        )

        self.assertEqual(
            summary.mean_sandbox_executions,
            10
        )

    def test_grouped_summaries(self):

        result = self.make_trial("passed")

        summary = summarize_results(
            [result]
        )

        self.assertIn(
            "autonomous_repair",
            summary["by_condition"]
        )

        self.assertIn(
            "autonomous_repair/easy",
            summary["by_difficulty"]
        )

        self.assertIn(
            "autonomous_repair/example",
            summary["by_task"]
        )

    def test_empty_experiment_summary(self):

        result = summarize_results([])

        self.assertEqual(
            result["by_condition"],
            {}
        )

    def test_empty_condition_rejected(self):

        with self.assertRaises(ValueError):

            summarize_condition(
                self.condition.name,
                []
            )


if __name__ == "__main__":

    unittest.main()