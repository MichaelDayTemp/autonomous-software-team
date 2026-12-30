
import json
import unittest

from unittest.mock import Mock

from pydantic import ValidationError

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult
)

from evaluation.acceptance_evaluator import (
    AcceptanceCase,
    AcceptanceSuite,
    AcceptanceEvaluator,
    ACCEPTANCE_PREFIX,
    build_acceptance_harness
)


class TestAcceptanceEvaluator(unittest.TestCase):

    def setUp(self):

        self.executor = Mock(spec=DockerExecutor)

        self.executor.capture_snapshot.return_value = {
            "calculator.py":
                "def add(a, b): return a + b"
        }

        self.evaluator = AcceptanceEvaluator(
            self.executor
        )

        self.suite = AcceptanceSuite(
            task_id="calculator",
            module="calculator",
            function="add",
            cases=[
                AcceptanceCase(
                    id="case-1",
                    args=[2, 3],
                    expected=5
                ),
                AcceptanceCase(
                    id="case-2",
                    args=[-2, 3],
                    expected=1
                )
            ]
        )

    def make_execution(self, output):

        return ExecutionResult(
            status="completed",
            exit_code=0,
            stdout=(
                ACCEPTANCE_PREFIX
                + json.dumps(output)
                + "\n"
            ),
            stderr="",
            duration_seconds=0.1
        )

    def test_all_cases_pass(self):

        self.executor.run_harness.side_effect = [
            self.make_execution(5),
            self.make_execution(1)
        ]

        result = self.evaluator.evaluate(
            self.suite
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(result.passed_cases, 2)

    def test_incorrect_answer_rejected(self):

        self.executor.run_harness.side_effect = [
            self.make_execution(5),
            self.make_execution(99)
        ]

        result = self.evaluator.evaluate(
            self.suite
        )

        self.assertFalse(result.succeeded)
        self.assertEqual(result.passed_cases, 1)

    def test_boolean_not_equal_to_integer(self):

        case = AcceptanceCase(
            id="integer",
            args=[],
            expected=1
        )

        result = self.evaluator._evaluate_case(
            case,
            self.make_execution(True)
        )

        self.assertEqual(result.status, "failed")

    def test_dictionary_order_ignored(self):

        case = AcceptanceCase(
            id="dictionary",
            args=[],
            expected={"a": 1, "b": 2}
        )

        result = self.evaluator._evaluate_case(
            case,
            self.make_execution({"b": 2, "a": 1})
        )

        self.assertEqual(result.status, "passed")

    def test_execution_error(self):

        execution = ExecutionResult(
            status="timed_out",
            exit_code=None,
            stdout="",
            stderr="",
            duration_seconds=15.0
        )

        result = self.evaluator._evaluate_case(
            self.suite.cases[0],
            execution
        )

        self.assertEqual(
            result.status,
            "execution_error"
        )

    def test_invalid_output(self):

        execution = ExecutionResult(
            status="completed",
            exit_code=0,
            stdout=ACCEPTANCE_PREFIX + "not-json",
            stderr="",
            duration_seconds=0.1
        )

        result = self.evaluator._evaluate_case(
            self.suite.cases[0],
            execution
        )

        self.assertEqual(
            result.status,
            "invalid_output"
        )

    def test_same_snapshot_used_for_all_cases(self):

        self.executor.run_harness.side_effect = [
            self.make_execution(5),
            self.make_execution(1)
        ]

        self.evaluator.evaluate(self.suite)

        self.executor.capture_snapshot.assert_called_once()

        snapshot = (
            self.executor.capture_snapshot.return_value
        )

        for call in (
            self.executor.run_harness.call_args_list
        ):

            self.assertIs(
                call.kwargs["snapshot"],
                snapshot
            )

    def test_empty_suite_rejected(self):

        with self.assertRaises(ValidationError):

            AcceptanceSuite(
                task_id="empty",
                module="calculator",
                function="add",
                cases=[]
            )

    def test_invalid_module_rejected(self):

        with self.assertRaises(ValidationError):

            AcceptanceSuite(
                task_id="invalid",
                module="../outside",
                function="add",
                cases=self.suite.cases
            )

    def test_duplicate_case_ids_rejected(self):

        with self.assertRaises(ValidationError):

            AcceptanceSuite(
                task_id="duplicate",
                module="calculator",
                function="add",
                cases=[
                    self.suite.cases[0],
                    self.suite.cases[0]
                ]
            )

    def test_expected_answer_not_in_harness(self):

        case = AcceptanceCase(
            id="private-answer",
            args=[2, 3],
            expected="PRIVATE_EXPECTED_VALUE"
        )

        harness = build_acceptance_harness(
            "calculator",
            "add",
            case.args
        )

        self.assertNotIn(
            "PRIVATE_EXPECTED_VALUE",
            harness
        )

    def test_infrastructure_error_stops_evaluation(self):

        self.executor.run_harness.return_value = (
            ExecutionResult(
                status="infrastructure_error",
                exit_code=None,
                stdout="",
                stderr="",
                duration_seconds=0.1
            )
        )

        result = self.evaluator.evaluate(
            self.suite
        )

        self.assertEqual(result.status, "incomplete")

        self.assertFalse(result.succeeded)

        self.executor.run_harness.assert_called_once()


if __name__ == "__main__":
    unittest.main()
