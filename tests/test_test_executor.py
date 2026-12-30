
import json
import unittest

from unittest.mock import Mock

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult
)

from evaluation.test_executor import (
    TestExecutor,
    REPORT_PREFIX,
    UNITTEST_HARNESS
)


class TestTestExecutor(unittest.TestCase):

    def setUp(self):

        self.executor = Mock(spec=DockerExecutor)

        self.tester = TestExecutor(self.executor)

    def make_report(self, **changes):

        report = {
            "tests_run": 2,
            "passed": 2,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "expected_failures": 0,
            "unexpected_successes": 0,
            "discovery_errors": [],
            "diagnostics": []
        }

        report.update(changes)

        return report

    def make_execution(
        self,
        report,
        exit_code=0,
        status="completed",
        truncated=False
    ):

        stdout = (
            REPORT_PREFIX
            + json.dumps(report)
            + "\n"
        )

        return ExecutionResult(
            status=status,
            exit_code=exit_code,
            stdout=stdout,
            stderr="",
            duration_seconds=0.1,
            output_truncated=truncated
        )

    def test_passing_tests(self):

        self.executor.run_harness.return_value = (
            self.make_execution(
                self.make_report()
            )
        )

        result = self.tester.run_tests()

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.summary.passed,
            2
        )

        self.executor.run_harness.assert_called_once_with(
            UNITTEST_HARNESS
        )

    def test_assertion_failure(self):

        execution = self.make_execution(
            self.make_report(
                passed=1,
                failures=1,
                diagnostics=["Expected 5 but received 2."]
            ),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.summary.failures, 1)

        self.assertIn(
            "Expected 5",
            result.summary.diagnostics[0]
        )

    def test_runtime_error(self):

        execution = self.make_execution(
            self.make_report(
                passed=1,
                errors=1
            ),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.summary.errors, 1)

    def test_empty_suite(self):

        execution = self.make_execution(
            self.make_report(
                tests_run=0,
                passed=0
            ),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(result.status, "no_tests")
        self.assertFalse(result.succeeded)

    def test_skipped_test_is_not_success(self):

        execution = self.make_execution(
            self.make_report(
                passed=1,
                skipped=1
            ),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(result.status, "failed")

    def test_discovery_error(self):

        execution = self.make_execution(
            self.make_report(
                tests_run=1,
                passed=0,
                errors=1,
                discovery_errors=["SyntaxError"]
            ),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "discovery_error"
        )

    def test_execution_timeout(self):

        execution = self.make_execution(
            self.make_report(),
            exit_code=None,
            status="timed_out"
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "execution_error"
        )

    def test_missing_report(self):

        execution = ExecutionResult(
            status="completed",
            exit_code=0,
            stdout="No structured report",
            stderr="",
            duration_seconds=0.1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "invalid_report"
        )

    def test_invalid_report_fields(self):

        for changes in (
            {"passed": -1},
            {"passed": 3},
            {"passed": "2"},
            {"unexpected_field": True}
        ):

            with self.subTest(changes=changes):

                execution = self.make_execution(
                    self.make_report(**changes)
                )

                result = self.tester.interpret_execution(
                    execution
                )

                self.assertEqual(
                    result.status,
                    "invalid_report"
                )

    def test_exit_code_mismatch(self):

        execution = self.make_execution(
            self.make_report(),
            exit_code=1
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "invalid_report"
        )

    def test_duplicate_reports(self):

        execution = self.make_execution(
            self.make_report()
        )

        execution = execution.model_copy(
            update={
                "stdout": execution.stdout * 2
            }
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "invalid_report"
        )

    def test_truncated_report(self):

        execution = self.make_execution(
            self.make_report(),
            truncated=True
        )

        result = self.tester.interpret_execution(
            execution
        )

        self.assertEqual(
            result.status,
            "execution_error"
        )


if __name__ == "__main__":
    unittest.main()
