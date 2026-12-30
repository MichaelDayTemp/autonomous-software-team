
import json
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from agents.agent import Agent
from agents.agent_config import AgentConfig

from tools.tool_registry import (
    ToolRegistry,
    ToolArguments
)

from core.usage_tracker import UsageTracker


class WriteArguments(ToolArguments):
    value: int


class TestAgent(unittest.TestCase):

    def setUp(self):

        self.client = Mock()
        self.tracker = UsageTracker()

        self.registry = ToolRegistry()

        self.write_function = Mock(
            return_value={"saved": True}
        )

        self.registry.register(
            name="write_value",
            description="Simulate a state-changing operation.",
            schema=WriteArguments,
            function=self.write_function,
            requires_write=True
        )

    def make_agent(
        self,
        can_write=False,
        allowed_tools=("write_value",),
        max_steps=3
    ):

        config = AgentConfig(
            name="test_agent",
            instructions="Perform the requested test objective.",
            allowed_tools=allowed_tools,
            max_steps=max_steps,
            can_write=can_write
        )

        return Agent(
            config=config,
            client=self.client,
            model="gpt-6-luna",
            tracker=self.tracker,
            registry=self.registry
        )

    def make_response(
        self,
        output=None,
        text="",
        response_id="resp_test"
    ):

        return SimpleNamespace(
            id=response_id,
            status="completed",
            output=output or [],
            output_text=text,
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=50
            )
        )

    def make_tool_call(self):

        return SimpleNamespace(
            type="function_call",
            name="write_value",
            arguments='{"value": 42}',
            call_id="call_test"
        )

    def test_configuration_used(self):

        agent = self.make_agent()

        self.client.responses.create.return_value = (
            self.make_response(text="Task complete.")
        )

        result = agent.run("Test objective")

        self.assertEqual(result, "Task complete.")

        request = (
            self.client.responses.create.call_args.kwargs
        )

        self.assertEqual(
            request["instructions"],
            agent.config.instructions
        )

        self.assertEqual(
            request["input"],
            "Test objective"
        )

        names = {
            tool["name"]
            for tool in request["tools"]
        }

        self.assertEqual(names, {"write_value"})

        self.assertEqual(
            self.tracker.request_count, 1
        )

    def test_write_requires_both_permissions(self):

        combinations = [
            (False, False),
            (False, True),
            (True, False),
            (True, True)
        ]

        for role_permission, run_permission in combinations:

            with self.subTest(
                role=role_permission,
                run=run_permission
            ):

                self.client.reset_mock()
                self.write_function.reset_mock()

                agent = self.make_agent(
                    can_write=role_permission
                )

                self.client.responses.create.side_effect = [
                    self.make_response(
                        output=[self.make_tool_call()],
                        response_id="resp_first"
                    ),
                    self.make_response(
                        text="Finished.",
                        response_id="resp_second"
                    )
                ]

                agent.run(
                    "Write value",
                    allow_writes=run_permission
                )

                expected = (
                    role_permission and run_permission
                )

                if expected:

                    self.write_function.assert_called_once_with(
                        value=42
                    )

                else:

                    self.write_function.assert_not_called()

                second_request = (
                    self.client.responses.create
                    .call_args_list[1].kwargs
                )

                tool_result = json.loads(
                    second_request["input"][0]["output"]
                )

                self.assertEqual(
                    tool_result["success"],
                    expected
                )

    def test_unlisted_tool_is_blocked(self):

        agent = self.make_agent(
            can_write=True,
            allowed_tools=()
        )

        self.client.responses.create.side_effect = [
            self.make_response(
                output=[self.make_tool_call()]
            ),
            self.make_response(
                text="Finished."
            )
        ]

        agent.run(
            "Attempt unauthorized tool",
            allow_writes=True
        )

        self.write_function.assert_not_called()

        first_request = (
            self.client.responses.create
            .call_args_list[0].kwargs
        )

        self.assertEqual(
            first_request["tools"],
            []
        )

        second_request = (
            self.client.responses.create
            .call_args_list[1].kwargs
        )

        tool_result = json.loads(
            second_request["input"][0]["output"]
        )

        self.assertFalse(tool_result["success"])

    def test_execution_limit_applied(self):

        agent = self.make_agent(
            can_write=True,
            max_steps=1
        )

        self.client.responses.create.return_value = (
            self.make_response(
                output=[self.make_tool_call()]
            )
        )

        with self.assertRaises(RuntimeError):

            agent.run(
                "Repeated execution",
                allow_writes=True
            )

        self.assertEqual(
            self.client.responses.create.call_count,
            1
        )

        self.write_function.assert_not_called()

    def test_invalid_config(self):

        with self.assertRaises(ValueError):

            AgentConfig(
                name="invalid_agent",
                instructions="Test.",
                allowed_tools=(),
                max_steps=0
            )


if __name__ == "__main__":
    unittest.main()
