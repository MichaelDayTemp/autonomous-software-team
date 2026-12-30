import json
import unittest

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from unittest.mock import Mock, patch

from agents.agent import Agent

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG
)

from agents.backend_developer import (
    build_backend_developer_registry,
    create_backend_developer
)

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager

from tools.tool_registry import ToolArguments


class EmptyArguments(ToolArguments):

    pass


class TestBackendDeveloper(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.workspace = WorkspaceManager(
            self.directory.name
        )

        self.client = Mock()

        self.tracker = UsageTracker()

        self.executor = Mock()

        self.test_executor = Mock()

        self.registry = build_backend_developer_registry(
            workspace=self.workspace,
            executor=self.executor,
            test_executor=self.test_executor
        )

        self.model = "gpt-6-luna"


    def make_agent(self, config=None):

        return Agent(
            config=config or BACKEND_DEVELOPER_CONFIG,
            client=self.client,
            model=self.model,
            tracker=self.tracker,
            registry=self.registry
        )


    def make_response(
        self,
        response_id,
        output=None,
        text="",
        status="completed"
    ):

        return SimpleNamespace(
            id=response_id,
            status=status,
            output=output or [],
            output_text=text,
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=50
            )
        )


    def make_call(
        self,
        name,
        arguments,
        call_id
    ):

        return SimpleNamespace(
            type="function_call",
            name=name,
            arguments=json.dumps(arguments),
            call_id=call_id
        )


    def get_tool_names(self, registry):

        return {
            tool["name"]
            for tool in registry.definitions()
        }


    def test_developer_configuration(self):

        config = BACKEND_DEVELOPER_CONFIG

        self.assertEqual(
            config.name,
            "backend_developer"
        )

        self.assertTrue(config.can_write)

        self.assertEqual(config.max_steps, 16)

        self.assertEqual(
            set(config.allowed_tools),
            {
                "list_files",
                "read_file",
                "write_file",
                "run_python",
                "run_tests"
            }
        )


    def test_registry_contains_expected_tools(self):

        self.assertEqual(
            self.get_tool_names(self.registry),
            set(BACKEND_DEVELOPER_CONFIG.allowed_tools)
        )


    def test_factory_constructs_expected_dependencies(self):

        with (
            patch(
                "agents.backend_developer.DockerExecutor"
            ) as executor_class,

            patch(
                "agents.backend_developer.TestExecutor"
            ) as tester_class
        ):

            agent = create_backend_developer(
                client=self.client,
                model=self.model,
                tracker=self.tracker,
                workspace=self.workspace
            )

            executor_class.assert_called_once_with(
                self.workspace
            )

            tester_class.assert_called_once_with(
                executor_class.return_value
            )

        self.assertIsInstance(agent, Agent)

        self.assertEqual(
            agent.config,
            BACKEND_DEVELOPER_CONFIG
        )

        self.assertEqual(
            self.get_tool_names(agent.runner.registry),
            set(BACKEND_DEVELOPER_CONFIG.allowed_tools)
        )


    def test_factory_rejects_unsupported_model(self):

        with patch(
            "agents.backend_developer.DockerExecutor"
        ) as executor_class:

            with self.assertRaises(ValueError):

                create_backend_developer(
                    client=self.client,
                    model="unsupported-model",
                    tracker=self.tracker,
                    workspace=self.workspace
                )

            executor_class.assert_not_called()

        self.client.responses.create.assert_not_called()


    def test_registry_routes_execution_tools(self):

        self.executor.run_python.return_value = {
            "status": "completed",
            "exit_code": 0
        }

        result = self.registry.execute(
            name="run_python",
            arguments='{"path":"solution.py"}',
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.executor.run_python.assert_called_once_with(
            path="solution.py"
        )


    def test_registry_routes_testing_tools(self):

        self.test_executor.run_tests.return_value = {
            "status": "passed"
        }

        result = self.registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.test_executor.run_tests.assert_called_once_with()


    def test_active_tools_require_request_authorization(self):

        self.workspace.write_file(
            "existing.py",
            "x = 1"
        )

        active_calls = [
            (
                "write_file",
                {
                    "path": "solution.py",
                    "content": "x = 2"
                }
            ),
            (
                "run_python",
                {"path": "existing.py"}
            ),
            (
                "run_tests",
                {}
            )
        ]

        for name, arguments in active_calls:

            with self.subTest(tool=name):

                result = self.registry.execute(
                    name=name,
                    arguments=json.dumps(arguments),
                    allow_writes=False
                )

                self.assertFalse(result["success"])

        self.executor.run_python.assert_not_called()

        self.test_executor.run_tests.assert_not_called()

        self.assertFalse(
            (
                Path(self.directory.name)
                / "solution.py"
            ).exists()
        )


    def test_read_operations_without_write_authorization(self):

        self.workspace.write_file(
            "example.py",
            "x = 1"
        )

        listed = self.registry.execute(
            name="list_files",
            arguments='{"path":"."}',
            allow_writes=False
        )

        read = self.registry.execute(
            name="read_file",
            arguments='{"path":"example.py"}',
            allow_writes=False
        )

        self.assertTrue(listed["success"])

        self.assertTrue(read["success"])


    def test_unrelated_registered_tool_is_not_exposed(self):

        forbidden_function = Mock()

        self.registry.register(
            name="create_ticket",
            description="Create a development ticket.",
            schema=EmptyArguments,
            function=forbidden_function,
            requires_write=True
        )

        agent = self.make_agent()

        self.assertNotIn(
            "create_ticket",
            self.get_tool_names(agent.runner.registry)
        )

        result = agent.runner.registry.execute(
            name="create_ticket",
            arguments="{}",
            allow_writes=True
        )

        self.assertFalse(result["success"])

        forbidden_function.assert_not_called()


    def test_mocked_development_workflow(self):

        source = (
            "def add(a, b):\n"
            "    return a + b\n"
        )

        tests = (
            "import unittest\n"
            "from solution import add\n\n"
            "class AdditionTests(unittest.TestCase):\n"
            "    def test_add(self):\n"
            "        self.assertEqual(add(2, 3), 5)\n"
        )

        self.test_executor.run_tests.return_value = {
            "status": "passed",
            "summary": {
                "tests_run": 1,
                "passed": 1
            }
        }

        self.client.responses.create.side_effect = [
            self.make_response(
                "response_1",
                output=[
                    self.make_call(
                        "list_files",
                        {"path": "."},
                        "call_1"
                    )
                ]
            ),

            self.make_response(
                "response_2",
                output=[
                    self.make_call(
                        "write_file",
                        {
                            "path": "solution.py",
                            "content": source
                        },
                        "call_2"
                    )
                ]
            ),

            self.make_response(
                "response_3",
                output=[
                    self.make_call(
                        "write_file",
                        {
                            "path": "tests/test_solution.py",
                            "content": tests
                        },
                        "call_3"
                    )
                ]
            ),

            self.make_response(
                "response_4",
                output=[
                    self.make_call(
                        "run_tests",
                        {},
                        "call_4"
                    )
                ]
            ),

            self.make_response(
                "response_5",
                text="Implemented addition. Tests passed."
            )
        ]

        agent = self.make_agent()

        result = agent.run(
            objective="Implement and test addition.",
            allow_writes=True
        )

        self.assertEqual(
            result,
            "Implemented addition. Tests passed."
        )

        root = Path(self.directory.name)

        self.assertEqual(
            (root / "solution.py").read_text(),
            source
        )

        self.assertEqual(
            (
                root
                / "tests"
                / "test_solution.py"
            ).read_text(),
            tests
        )

        self.test_executor.run_tests.assert_called_once_with()

        self.assertEqual(
            self.client.responses.create.call_count,
            5
        )

        final_request = (
            self.client.responses.create.call_args.kwargs
        )

        self.assertEqual(
            final_request["previous_response_id"],
            "response_4"
        )

        output = final_request["input"][0]

        self.assertEqual(
            output["call_id"],
            "call_4"
        )

        tool_result = json.loads(output["output"])

        self.assertTrue(tool_result["success"])

        self.assertEqual(
            tool_result["result"]["status"],
            "passed"
        )

        self.assertEqual(
            self.tracker.total_input_tokens,
            500
        )

        self.assertEqual(
            self.tracker.total_output_tokens,
            250
        )

        self.assertEqual(
            self.tracker.agent_usage[
                "backend_developer"
            ]["requests"],
            5
        )


    def test_agent_denies_unapproved_write(self):

        self.client.responses.create.side_effect = [
            self.make_response(
                "response_1",
                output=[
                    self.make_call(
                        "write_file",
                        {
                            "path": "solution.py",
                            "content": "x = 1"
                        },
                        "call_1"
                    )
                ]
            ),

            self.make_response(
                "response_2",
                text="Write permission was denied."
            )
        ]

        agent = self.make_agent()

        agent.run(
            objective="Create solution.py",
            allow_writes=False
        )

        result = json.loads(
            self.client.responses.create
            .call_args.kwargs["input"][0]["output"]
        )

        self.assertFalse(result["success"])

        self.assertFalse(
            (
                Path(self.directory.name)
                / "solution.py"
            ).exists()
        )


    def test_empty_objective_rejected(self):

        agent = self.make_agent()

        with self.assertRaises(ValueError):

            agent.run(
                objective="   ",
                allow_writes=True
            )

        self.client.responses.create.assert_not_called()


    def test_agent_enforces_iteration_limit(self):

        config = replace(
            BACKEND_DEVELOPER_CONFIG,
            max_steps=2
        )

        self.client.responses.create.side_effect = [
            self.make_response(
                "response_1",
                output=[
                    self.make_call(
                        "list_files",
                        {"path": "."},
                        "call_1"
                    )
                ]
            ),

            self.make_response(
                "response_2",
                output=[
                    self.make_call(
                        "write_file",
                        {
                            "path": "solution.py",
                            "content": "x = 1"
                        },
                        "call_2"
                    )
                ]
            )
        ]

        agent = self.make_agent(config)

        with self.assertRaises(RuntimeError):

            agent.run(
                objective="Create a Python file.",
                allow_writes=True
            )

        self.assertEqual(
            self.client.responses.create.call_count,
            2
        )

        self.assertFalse(
            (
                Path(self.directory.name)
                / "solution.py"
            ).exists()
        )


    def test_incomplete_api_response(self):

        self.client.responses.create.return_value = (
            self.make_response(
                "response_1",
                status="incomplete"
            )
        )

        agent = self.make_agent()

        with self.assertRaises(RuntimeError):

            agent.run(
                objective="Implement addition.",
                allow_writes=True
            )

        self.assertEqual(
            self.tracker.request_count,
            1
        )


    def test_api_receives_only_developer_tools(self):

        self.client.responses.create.return_value = (
            self.make_response(
                "response_1",
                text="Finished."
            )
        )

        agent = self.make_agent()

        agent.run(
            objective="Inspect the workspace."
        )

        arguments = (
            self.client.responses.create.call_args.kwargs
        )

        names = {
            tool["name"]
            for tool in arguments["tools"]
        }

        self.assertEqual(
            names,
            set(BACKEND_DEVELOPER_CONFIG.allowed_tools)
        )

        self.assertFalse(
            arguments["parallel_tool_calls"]
        )

    def test_forged_unauthorized_tool_call(self):

        forbidden = Mock()

        self.registry.register(
            name="create_ticket",
            description="Create a ticket.",
            schema=EmptyArguments,
            function=forbidden,
            requires_write=True
        )

        self.client.responses.create.side_effect = [
            self.make_response(
                "response_1",
                output=[
                    self.make_call(
                        "create_ticket",
                        {},
                        "call_1"
                    )
                ]
            ),
            self.make_response(
                "response_2",
                text="Requested tool unavailable."
            )
        ]

        agent = self.make_agent()

        agent.run(
            objective="Create a ticket.",
            allow_writes=True
        )

        result = json.loads(
            self.client.responses.create
            .call_args.kwargs["input"][0]["output"]
        )

        self.assertFalse(result["success"])

        forbidden.assert_not_called()

if __name__ == "__main__":

    unittest.main()