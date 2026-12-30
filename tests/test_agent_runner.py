
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from agents.agent_runner import AgentRunner
from core.usage_tracker import UsageTracker


class TestAgentRunner(unittest.TestCase):

    def setUp(self):

        self.client = Mock()

        self.registry = Mock()

        self.registry.definitions.return_value = []

        self.tracker = UsageTracker()

        self.runner = AgentRunner(
            client=self.client,
            model="gpt-6-luna",
            tracker=self.tracker,
            registry=self.registry
        )

    def make_response(
        self,
        output=None,
        text="",
        response_id="resp_test",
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

    def make_tool_call(self):

        return SimpleNamespace(
            type="function_call",
            name="list_tickets",
            arguments="{}",
            call_id="call_test"
        )

    def test_final_response(self):

        self.client.responses.create.return_value = (
            self.make_response(
                text="Task completed."
            )
        )

        result = self.runner.run(
            objective="Test objective",
            instructions="Test instructions",
            agent_name="product_manager"
        )

        self.assertEqual(result, "Task completed.")

        self.registry.execute.assert_not_called()

        self.assertEqual(
            self.tracker.request_count, 1
        )

    def test_tool_execution(self):

        first = self.make_response(
            output=[self.make_tool_call()],
            response_id="resp_first"
        )

        second = self.make_response(
            text="No tickets exist.",
            response_id="resp_second"
        )

        self.client.responses.create.side_effect = [
            first,
            second
        ]

        self.registry.execute.return_value = {
            "success": True,
            "result": []
        }

        result = self.runner.run(
            objective="List tickets",
            instructions="Test instructions",
            agent_name="product_manager"
        )

        self.assertEqual(result, "No tickets exist.")

        self.registry.execute.assert_called_once_with(
            name="list_tickets",
            arguments="{}",
            allow_writes=False
        )

        self.assertEqual(
            self.tracker.request_count, 2
        )

        second_request = (
            self.client.responses.create
            .call_args_list[1].kwargs
        )

        self.assertEqual(
            second_request["previous_response_id"],
            "resp_first"
        )

        self.assertEqual(
            second_request["input"][0]["call_id"],
            "call_test"
        )

    def test_execution_limit(self):

        self.client.responses.create.return_value = (
            self.make_response(
                output=[self.make_tool_call()]
            )
        )

        self.registry.execute.return_value = {
            "success": True,
            "result": []
        }

        with self.assertRaises(RuntimeError):

            self.runner.run(
                objective="Repeated tool execution",
                instructions="Test instructions",
                agent_name="product_manager",
                max_steps=3
            )

        self.assertEqual(
            self.client.responses.create.call_count,
            3
        )

        self.assertEqual(
            self.registry.execute.call_count,
            2
        )

    def test_incomplete_response(self):

        self.client.responses.create.return_value = (
            self.make_response(
                output=[self.make_tool_call()],
                status="incomplete"
            )
        )

        with self.assertRaises(RuntimeError):

            self.runner.run(
                objective="Test objective",
                instructions="Test instructions",
                agent_name="product_manager"
            )

        self.registry.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
