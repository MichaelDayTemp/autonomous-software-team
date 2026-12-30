import unittest

from unittest.mock import Mock

from sandbox.docker_executor import ExecutionResult

from evaluation.test_executor import (
    TestExecutor,
    TestExecutionResult
)

from tools.testing_tools import (
    TestingToolRegistry,
    register_testing_tools
)

from tools.tool_registry import ToolRegistry


class TestTestingTools(unittest.TestCase):

    def setUp(self):

        self.tester = Mock(spec=TestExecutor)

        self.tester.run_tests.return_value = (
            TestExecutionResult(
                status="failed",
                execution=ExecutionResult(
                    status="completed",
                    exit_code=1,
                    stdout="",
                    stderr="Assertion failed",
                    duration_seconds=0.1
                )
            )
        )

        self.registry = TestingToolRegistry(
            self.tester
        )

    def test_authorized_execution(self):

        result = self.registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.tester.run_tests.assert_called_once_with()

    def test_unauthorized_execution(self):

        result = self.registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=False
        )

        self.assertFalse(result["success"])

        self.tester.run_tests.assert_not_called()

    def test_extra_arguments_rejected(self):

        result = self.registry.execute(
            name="run_tests",
            arguments='{"directory": "/tmp"}',
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.tester.run_tests.assert_not_called()

    def test_failed_tests_are_valid_tool_result(self):

        result = self.registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"]["status"],
            "failed"
        )

    def test_registration_composition(self):

        registry = ToolRegistry()

        register_testing_tools(
            registry,
            self.tester
        )

        definitions = registry.definitions()

        self.assertEqual(
            definitions[0]["name"],
            "run_tests"
        )

        self.assertEqual(
            definitions[0]["parameters"]["properties"],
            {}
        )


if __name__ == "__main__":
    unittest.main()
