import json
import unittest

from tempfile import TemporaryDirectory

from types import SimpleNamespace

from unittest.mock import Mock, patch

from agents.agent_runner import AgentRunner

from core.usage_tracker import UsageTracker

from tools.filesystem_tools import (
    FilesystemToolRegistry
)

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult,
    InfrastructureFailure
)

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget,
    BudgetExceeded
)


class TestBudgetIntegration(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.workspace = WorkspaceManager(
            self.directory.name
        )

        self.tracker = UsageTracker()

        self.budget = TaskBudget(
            limits=DevelopmentLimits(
                max_api_requests=1,
                max_executions=1
            ),
            tracker=self.tracker
        )

        self.client = Mock()


    def make_response(self):

        return SimpleNamespace(
            id="response_1",
            status="completed",
            output=[
                SimpleNamespace(
                    type="function_call",
                    name="list_files",
                    arguments=json.dumps(
                        {"path": "."}
                    ),
                    call_id="call_1"
                )
            ],
            output_text="",
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=50
            )
        )


    def test_agent_runner_enforces_request_budget(self):

        self.client.responses.create.return_value = (
            self.make_response()
        )

        runner = AgentRunner(
            client=self.client,
            model="gpt-6-luna",
            tracker=self.tracker,
            registry=FilesystemToolRegistry(
                self.workspace
            ),
            budget=self.budget
        )

        with self.assertRaises(BudgetExceeded):

            runner.run(
                objective="Inspect workspace.",
                instructions="Inspect files.",
                agent_name="backend_developer",
                max_steps=5
            )

        self.client.responses.create.assert_called_once()

        self.assertEqual(
            self.budget.api_requests,
            1
        )


    def test_missing_usage_prevents_continuation(self):

        response = self.make_response()

        response.usage = None

        self.client.responses.create.return_value = (
            response
        )

        registry = FilesystemToolRegistry(
            self.workspace
        )

        runner = AgentRunner(
            client=self.client,
            model="gpt-6-luna",
            tracker=self.tracker,
            registry=registry,
            budget=self.budget
        )

        with patch.object(
            registry,
            "execute"
        ) as execute:

            with self.assertRaises(RuntimeError):

                runner.run(
                    objective="Inspect workspace.",
                    instructions="Inspect files.",
                    agent_name="backend_developer",
                    max_steps=5
                )

            execute.assert_not_called()


    def test_docker_budget_prevents_new_execution(self):

        self.workspace.write_file(
            "solution.py",
            "print(1)"
        )

        executor = DockerExecutor(
            workspace=self.workspace,
            budget=self.budget
        )

        self.budget.before_execution()

        with patch(
            "sandbox.docker_executor.subprocess.run"
        ) as subprocess_run:

            with self.assertRaises(BudgetExceeded):

                executor.run_python(
                    path="solution.py"
                )

            subprocess_run.assert_not_called()

        self.assertEqual(
            self.budget.executions,
            1
        )


    def test_harness_uses_same_execution_budget(self):

        executor = DockerExecutor(
            workspace=self.workspace,
            budget=self.budget
        )

        self.budget.before_execution()

        with patch(
            "sandbox.docker_executor.subprocess.run"
        ) as subprocess_run:

            with self.assertRaises(BudgetExceeded):

                executor.run_harness(
                    "print(1)"
                )

            subprocess_run.assert_not_called()


    def test_infrastructure_failure_is_fatal(self):

        self.workspace.write_file(
            "solution.py",
            "print(1)"
        )

        executor = DockerExecutor(
            workspace=self.workspace,
            budget=self.budget
        )

        failure = ExecutionResult(
            status="infrastructure_error",
            exit_code=None,
            stdout="",
            stderr="",
            duration_seconds=0.0,
            error="Docker unavailable."
        )

        with patch.object(
            executor,
            "_execute_snapshot",
            return_value=failure
        ):

            with self.assertRaises(
                InfrastructureFailure
            ):

                executor.run_python(
                    path="solution.py"
                )


    def test_blocked_executor_remains_blocked(self):

        executor = DockerExecutor(
            workspace=self.workspace,
            budget=self.budget
        )

        executor._blocked = True

        with patch.object(
            executor,
            "_execute_snapshot"
        ) as execute:

            with self.assertRaises(
                InfrastructureFailure
            ):

                executor.run_harness(
                    "print(1)"
                )

            execute.assert_not_called()


    def test_budget_exception_escapes_tool_registry(self):

        self.workspace.write_file(
            "solution.py",
            "print(1)"
        )

        executor = DockerExecutor(
            workspace=self.workspace,
            budget=self.budget
        )

        from tools.execution_tools import (
            register_execution_tools
        )

        registry = FilesystemToolRegistry(
            self.workspace
        )

        register_execution_tools(
            registry,
            executor
        )

        self.budget.before_execution()

        with self.assertRaises(BudgetExceeded):

            registry.execute(
                name="run_python",
                arguments=json.dumps(
                    {"path": "solution.py"}
                ),
                allow_writes=True
            )


if __name__ == "__main__":

    unittest.main()