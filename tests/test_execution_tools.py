
import unittest

from unittest.mock import Mock

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult
)

from tools.execution_tools import (
    ExecutionToolRegistry,
    register_execution_tools
)

from tools.tool_registry import ToolRegistry


class TestExecutionTools(unittest.TestCase):

    def setUp(self):

        self.executor = Mock(
            spec=DockerExecutor
        )

        self.executor.run_python.return_value = (
            ExecutionResult(
                status="completed",
                exit_code=0,
                stdout="42\n",
                stderr="",
                duration_seconds=0.5
            )
        )

        self.registry = ExecutionToolRegistry(
            self.executor
        )

    def test_authorized_execution(self):

        result = self.registry.execute(
            name="run_python",
            arguments='{"path": "app.py"}',
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"]["stdout"],
            "42\n"
        )

        self.executor.run_python.assert_called_once_with(
            path="app.py"
        )

    def test_unauthorized_execution(self):

        result = self.registry.execute(
            name="run_python",
            arguments='{"path": "app.py"}',
            allow_writes=False
        )

        self.assertFalse(result["success"])

        self.executor.run_python.assert_not_called()

    def test_extra_arguments_rejected(self):

        result = self.registry.execute(
            name="run_python",

            arguments=(
                '{"path": "app.py", '
                '"command": "other-command"}'
            ),

            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.executor.run_python.assert_not_called()

    def test_program_failure_is_execution_result(self):

        self.executor.run_python.return_value = (
            ExecutionResult(
                status="completed",
                exit_code=1,
                stdout="",
                stderr="ZeroDivisionError",
                duration_seconds=0.2
            )
        )

        result = self.registry.execute(
            name="run_python",
            arguments='{"path": "broken.py"}',
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"]["exit_code"],
            1
        )

    def test_registration_composition(self):

        registry = ToolRegistry()

        register_execution_tools(
            registry,
            self.executor
        )

        definitions = registry.definitions()

        self.assertEqual(
            definitions[0]["name"],
            "run_python"
        )

        self.assertEqual(
            definitions[0]["parameters"]["required"],
            ["path"]
        )


if __name__ == "__main__":
    unittest.main()
