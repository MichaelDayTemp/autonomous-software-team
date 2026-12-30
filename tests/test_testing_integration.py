
import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionLimits
)

from evaluation.test_executor import TestExecutor

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceCase,
    AcceptanceEvaluator
)


@unittest.skipUnless(
    os.environ.get("RUN_DOCKER_TESTS") == "1",
    "Docker integration tests are opt-in."
)
class TestTestingIntegration(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.base = Path(self.directory.name)

        self.workspace = WorkspaceManager(
            self.base / "workspace"
        )

        self.executor = DockerExecutor(
            self.workspace
        )

        self.tester = TestExecutor(self.executor)

        self.evaluator = AcceptanceEvaluator(
            self.executor
        )

        self.suite = AcceptanceSuite(
            task_id="calculator",
            module="calculator",
            function="add",
            cases=[
                AcceptanceCase(
                    id="positive",
                    args=[2, 3],
                    expected=5
                ),
                AcceptanceCase(
                    id="negative",
                    args=[-2, 3],
                    expected=1
                )
            ]
        )

    def write_calculator(self, operator="+"):

        self.workspace.write_file(
            "calculator.py",
            "def add(a, b):\n"
            f"    return a {operator} b\n"
        )

    def write_tests(self, expected=5):

        self.workspace.write_file(
            "tests/test_calculator.py",
            "import unittest\n"
            "from calculator import add\n\n"
            "class CalculatorTests(unittest.TestCase):\n"
            "    def test_add(self):\n"
            f"        self.assertEqual(add(2, 3), {expected})\n"
        )

    def test_passing_unit_tests(self):

        self.write_calculator()
        self.write_tests()

        result = self.tester.run_tests()

        self.assertTrue(
            result.succeeded,
            result.model_dump()
        )

        self.assertEqual(result.summary.passed, 1)

    def test_failing_unit_tests(self):

        self.write_calculator(operator="-")
        self.write_tests()

        result = self.tester.run_tests()

        self.assertEqual(
            result.status,
            "failed",
            result.model_dump()
        )

        self.assertEqual(result.summary.failures, 1)

    def test_test_execution_error(self):

        self.workspace.write_file(
            "tests/test_example.py",
            "import unittest\n"
            "class ExampleTests(unittest.TestCase):\n"
            "    def test_error(self):\n"
            "        1 / 0\n"
        )

        result = self.tester.run_tests()

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.summary.errors, 1)

    def test_discovery_error(self):

        self.workspace.write_file(
            "tests/test_broken.py",
            "def invalid syntax:\n"
        )

        result = self.tester.run_tests()

        self.assertEqual(
            result.status,
            "discovery_error",
            result.model_dump()
        )

    def test_empty_workspace(self):

        result = self.tester.run_tests()

        self.assertEqual(
            result.status,
            "no_tests",
            result.model_dump()
        )

    def test_passing_acceptance_suite(self):

        self.write_calculator()

        result = self.evaluator.evaluate(
            self.suite
        )

        self.assertTrue(
            result.succeeded,
            result.model_dump()
        )

        self.assertEqual(result.passed_cases, 2)

    def test_independent_acceptance_rejects_bad_code(self):

        self.write_calculator(operator="-")

        self.write_tests(expected=-1)

        developer_result = self.tester.run_tests()

        self.assertTrue(
            developer_result.succeeded
        )

        acceptance = self.evaluator.evaluate(
            self.suite
        )

        self.assertFalse(acceptance.succeeded)

        self.assertEqual(
            acceptance.passed_cases,
            0
        )

    def test_harness_does_not_modify_workspace(self):

        self.write_calculator()
        self.write_tests()

        before = self.workspace.snapshot()

        self.tester.run_tests()

        after = self.workspace.snapshot()

        self.assertEqual(before, after)

    def test_test_timeout(self):

        executor = DockerExecutor(
            self.workspace,
            limits=ExecutionLimits(
                timeout_seconds=3
            )
        )

        tester = TestExecutor(executor)

        self.workspace.write_file(
            "tests/test_slow.py",
            "import time\n"
            "import unittest\n"
            "class SlowTests(unittest.TestCase):\n"
            "    def test_slow(self):\n"
            "        time.sleep(60)\n"
        )

        result = tester.run_tests()

        self.assertEqual(
            result.status,
            "execution_error"
        )

        self.assertEqual(
            result.execution.status,
            "timed_out"
        )


if __name__ == "__main__":
    unittest.main()
