import json
import unittest
import httpx2 as httpx

from types import SimpleNamespace
from unittest.mock import Mock, call

from openai import (
    APIConnectionError,
    APIStatusError
)

from agents.agent_runner import AgentRunner

from core.api_retry import (
    APIRetryPolicy,
    request_with_retry
)

from core.usage_tracker import UsageTracker

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits,
    BudgetExceeded
)

def connection_error():

    request = httpx.Request(
        method="POST",
        url="https://api.openai.com/v1/responses"
    )

    return APIConnectionError(
        request=request
    )


def status_error(
    status,
    code=None,
    headers=None
):

    request = httpx.Request(
        method="POST",
        url="https://api.openai.com/v1/responses"
    )

    response = httpx.Response(
        status_code=status,
        headers=headers or {},
        request=request
    )

    return APIStatusError(
        "Simulated API failure.",
        response=response,
        body={"code": code}
    )


class TestAPIRetry(unittest.TestCase):

    def setUp(self):

        self.tracker = UsageTracker()

        self.budget = TaskBudget(
            limits=DevelopmentLimits(),
            tracker=self.tracker
        )

        self.history = []

        self.sleeper = Mock()

        self.request = Mock()

        self.policy = APIRetryPolicy(
            max_retries=2,
            initial_delay_seconds=0.5,
            max_delay_seconds=8
        )

    def execute(self):

        return request_with_retry(
            self.request,
            budget=self.budget,
            policy=self.policy,
            history=self.history,
            sleeper=self.sleeper
        )

    def test_retry_disabled_by_default(self):

        self.policy = None

        self.request.side_effect = (
            connection_error()
        )

        with self.assertRaises(
            APIConnectionError
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            1
        )

        self.assertEqual(
            self.budget.api_requests,
            1
        )

        self.sleeper.assert_not_called()

    def test_transient_connection_recovery(self):

        self.request.side_effect = [
            connection_error(),
            connection_error(),
            "successful response"
        ]

        self.assertEqual(
            self.execute(),
            "successful response"
        )

        self.assertEqual(
            self.budget.api_requests,
            3
        )

        self.assertEqual(
            len(self.history),
            2
        )

        self.assertEqual(
            self.sleeper.call_args_list,
            [
                call(0.5),
                call(1.0)
            ]
        )

    def test_permanent_errors_are_not_retried(self):

        errors = [
            status_error(400),
            status_error(401),
            status_error(403),
            status_error(404),
            status_error(
                429,
                "insufficient_quota"
            ),
            status_error(
                429,
                "billing_not_active"
            ),
            status_error(
                429,
                "unknown_error"
            )
        ]

        for error in errors:

            with self.subTest(
                status=error.status_code,
                code=error.code
            ):

                self.request.reset_mock()

                self.request.side_effect = error

                with self.assertRaises(
                    APIStatusError
                ):

                    self.execute()

                self.assertEqual(
                    self.request.call_count,
                    1
                )

        self.sleeper.assert_not_called()

    def test_retry_after_header(self):

        self.request.side_effect = [
            status_error(
                429,
                "rate_limit_exceeded",
                {"retry-after": "3"}
            ),
            "success"
        ]

        self.assertEqual(
            self.execute(),
            "success"
        )

        self.sleeper.assert_called_once_with(
            3.0
        )

    def test_excessive_provider_delay_terminates(self):

        self.request.side_effect = status_error(
            429,
            "rate_limit_exceeded",
            {"retry-after": "60"}
        )

        with self.assertRaises(
            APIStatusError
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            1
        )

        self.sleeper.assert_not_called()

    def test_provider_retry_veto(self):

        self.request.side_effect = status_error(
            503,
            headers={
                "x-should-retry": "false"
            }
        )

        with self.assertRaises(
            APIStatusError
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            1
        )

        self.sleeper.assert_not_called()

    def test_retry_allowance_exhaustion(self):

        self.request.side_effect = status_error(
            503
        )

        with self.assertRaises(
            APIStatusError
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            3
        )

        self.assertEqual(
            self.budget.api_requests,
            3
        )

        self.assertEqual(
            len(self.history),
            3
        )

        self.assertFalse(
            self.history[-1][
                "retry_scheduled"
            ]
        )

    def test_retry_cannot_exceed_api_budget(self):

        self.budget = TaskBudget(
            limits=DevelopmentLimits(
                max_api_requests=1
            ),
            tracker=self.tracker
        )

        self.request.side_effect = (
            connection_error()
        )

        with self.assertRaises(
            BudgetExceeded
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            1
        )

        self.sleeper.assert_not_called()

    def test_backoff_cannot_exceed_duration_budget(self):

        self.budget = TaskBudget(
            limits=DevelopmentLimits(
                max_duration_seconds=0.25
            ),
            tracker=self.tracker,
            clock=lambda: 0.0
        )

        self.request.side_effect = (
            connection_error()
        )

        with self.assertRaises(
            BudgetExceeded
        ):

            self.execute()

        self.assertEqual(
            self.request.call_count,
            1
        )

        self.sleeper.assert_not_called()

    def test_api_retry_does_not_replay_tool_execution(self):

        client = Mock()

        client.with_options.return_value = (
            client
        )

        registry = Mock()

        registry.definitions.return_value = []

        registry.execute.return_value = {
            "success": True,
            "result": {
                "path": "solution.py"
            }
        }

        tool_call = SimpleNamespace(
            type="function_call",
            name="write_file",
            arguments=json.dumps({
                "path": "solution.py",
                "content": "def f(): return 1"
            }),
            call_id="call_write"
        )

        def response(
            response_id,
            output,
            text=""
        ):

            return SimpleNamespace(
                id=response_id,
                status="completed",
                output=output,
                output_text=text,
                usage=SimpleNamespace(
                    input_tokens=100,
                    output_tokens=50
                )
            )

        client.responses.create.side_effect = [
            response(
                "resp_initial",
                [tool_call]
            ),

            connection_error(),

            response(
                "resp_final",
                [],
                "Implementation completed."
            )
        ]

        runner = AgentRunner(
            client=client,
            model="gpt-6-luna",
            tracker=self.tracker,
            registry=registry,
            budget=self.budget
        )

        runner.api_retry_policy = APIRetryPolicy(
            max_retries=1,
            initial_delay_seconds=0,
            max_delay_seconds=0
        )

        result = runner.run(
            objective="Implement f().",
            instructions="Implement the requested function.",
            agent_name="backend_developer",
            max_steps=3,
            allow_writes=True
        )

        self.assertEqual(
            result,
            "Implementation completed."
        )

        registry.execute.assert_called_once()

        self.assertEqual(
            self.budget.api_requests,
            3
        )

        self.assertEqual(
            self.tracker.request_count,
            2
        )

        self.assertEqual(
            len(runner.tool_history),
            1
        )

        self.assertEqual(
            len(runner.api_retry_history),
            1
        )

        requests = (
            client.responses.create.call_args_list
        )

        # The failed API request and its retry must
        # contain the same conversational context.

        self.assertEqual(
            requests[1].kwargs,
            requests[2].kwargs
        )

        self.assertEqual(
            requests[2].kwargs[
                "previous_response_id"
            ],
            "resp_initial"
        )

        client.with_options.assert_called_with(
            max_retries=0
        )


if __name__ == "__main__":

    unittest.main()