import json
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from agents.agent import Agent

from agents.agent_profiles import (
    CODE_REVIEWER_CONFIG
)

from agents.code_reviewer import (
    create_code_reviewer,
    InvalidReviewOutput
)

from core.review_schemas import CodeReview
from core.usage_tracker import UsageTracker

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits,
    BudgetExceeded
)

from tools.tool_registry import ToolRegistry


MODEL = "gpt-6-luna"


def make_finding():

    return {
        "severity": "high",
        "category": "correctness",
        "file_path": "solution.py",
        "line_number": 2,
        "description": (
            "Empty input causes an IndexError."
        ),
        "recommendation": (
            "Handle empty lists before indexing."
        ),
        "blocking": True
    }


def make_review(**overrides):

    data = {
        "decision": "approved",
        "summary": "No blocking defects identified.",
        "findings": [],
        "validation_requirements": []
    }

    data.update(overrides)

    return data


def make_response(
    text="",
    status="completed",
    output=None
):

    return SimpleNamespace(
        id="resp_test",
        status=status,
        output=output or [],
        output_text=text,
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=50
        )
    )


class TestCodeReviewer(unittest.TestCase):

    def setUp(self):

        self.client = Mock()

        self.tracker = UsageTracker()

        self.reviewer = create_code_reviewer(
            client=self.client,
            model=MODEL,
            tracker=self.tracker
        )

    def perform_review(self):

        return self.reviewer.review(
            objective=(
                "Return the first list element, "
                "or None for an empty list."
            ),
            implementation_evidence=(
                "File: solution.py\n"
                "def safe_first(values):\n"
                "    return values[0]\n"
            )
        )

    def set_response(self, data):

        self.client.responses.create.return_value = (
            make_response(
                text=json.dumps(data)
            )
        )

    def test_approved_review(self):

        self.set_response(make_review())

        review = self.perform_review()

        self.assertIsInstance(review, CodeReview)
        self.assertTrue(review.approved)

    def test_rejected_review(self):

        self.set_response(
            make_review(
                decision="changes_requested",
                summary="An empty list causes an exception.",
                findings=[make_finding()]
            )
        )

        review = self.perform_review()

        self.assertFalse(review.approved)

        self.assertEqual(
            len(review.blocking_findings),
            1
        )

    def test_incomplete_review(self):

        self.set_response(
            make_review(
                decision="incomplete",
                summary="Insufficient implementation evidence."
            )
        )

        review = self.perform_review()

        self.assertEqual(
            review.decision,
            "incomplete"
        )

        self.assertFalse(review.approved)

    def test_missing_evidence_requires_no_api_request(self):

        review = self.reviewer.review(
            objective="Implement a function.",
            implementation_evidence="   "
        )

        self.assertEqual(
            review.decision,
            "incomplete"
        )

        self.client.responses.create.assert_not_called()

        self.assertEqual(
            self.tracker.request_count,
            0
        )

    def test_empty_objective(self):

        with self.assertRaises(ValueError):

            self.reviewer.review(
                objective=" ",
                implementation_evidence="def f(): pass"
            )

        self.client.responses.create.assert_not_called()

    def test_invalid_json(self):

        self.client.responses.create.return_value = (
            make_response(
                text="This is not valid JSON."
            )
        )

        with self.assertRaises(InvalidReviewOutput):

            self.perform_review()

    def test_contradictory_review(self):

        self.set_response(
            make_review(
                decision="approved",
                findings=[make_finding()]
            )
        )

        with self.assertRaises(InvalidReviewOutput):

            self.perform_review()

    def test_missing_required_field(self):

        data = make_review()

        del data["summary"]

        self.set_response(data)

        with self.assertRaises(InvalidReviewOutput):

            self.perform_review()

    def test_model_refusal(self):

        refusal = SimpleNamespace(
            type="refusal"
        )

        message = SimpleNamespace(
            type="message",
            content=[refusal]
        )

        self.client.responses.create.return_value = (
            make_response(
                output=[message]
            )
        )

        with self.assertRaises(RuntimeError):

            self.perform_review()

    def test_incomplete_api_response(self):

        self.client.responses.create.return_value = (
            make_response(
                status="incomplete"
            )
        )

        with self.assertRaises(RuntimeError):

            self.perform_review()

    def test_structured_output_configuration(self):

        self.set_response(make_review())

        self.perform_review()

        request = (
            self.client.responses.create
            .call_args.kwargs
        )

        response_format = request["text"]["format"]

        self.assertEqual(
            response_format["type"],
            "json_schema"
        )

        self.assertEqual(
            response_format["name"],
            "CodeReview"
        )

        self.assertTrue(response_format["strict"])

        self.assertEqual(
            response_format["schema"],
            CodeReview.model_json_schema()
        )

    def test_review_input_structure(self):

        self.set_response(make_review())

        self.perform_review()

        request = (
            self.client.responses.create
            .call_args.kwargs
        )

        review_input = json.loads(request["input"])

        self.assertIn(
            "programming_objective",
            review_input
        )

        self.assertIn(
            "implementation_evidence",
            review_input
        )

    def test_reviewer_has_no_tools(self):

        self.set_response(make_review())

        self.perform_review()

        request = (
            self.client.responses.create
            .call_args.kwargs
        )

        self.assertEqual(
            request["tools"],
            []
        )

        self.assertFalse(
            self.reviewer.config.can_write
        )

        self.assertEqual(
            self.reviewer.config.allowed_tools,
            ()
        )

    def test_usage_tracking(self):

        self.set_response(make_review())

        self.perform_review()

        self.assertEqual(
            self.tracker.request_count,
            1
        )

        usage = self.tracker.agent_usage[
            "code_reviewer"
        ]

        self.assertEqual(usage["requests"], 1)

        self.assertEqual(
            usage["input_tokens"],
            100
        )

        self.assertEqual(
            usage["output_tokens"],
            50
        )

        self.assertGreater(
            usage["estimated_cost_usd"],
            0
        )

    def test_backward_compatible_agent_execution(self):

        agent = Agent(
            config=CODE_REVIEWER_CONFIG,
            client=self.client,
            model=MODEL,
            tracker=self.tracker,
            registry=ToolRegistry()
        )

        self.client.responses.create.return_value = (
            make_response(
                text="Ordinary text response."
            )
        )

        response = agent.run(
            objective="Test ordinary agent execution."
        )

        self.assertEqual(
            response,
            "Ordinary text response."
        )

        request = (
            self.client.responses.create
            .call_args.kwargs
        )

        self.assertNotIn("text", request)

    def test_shared_budget(self):

        budget = TaskBudget(
            limits=DevelopmentLimits(
                max_api_requests=1
            ),
            tracker=self.tracker
        )

        reviewer = create_code_reviewer(
            client=self.client,
            model=MODEL,
            tracker=self.tracker,
            budget=budget
        )

        self.set_response(make_review())

        reviewer.review(
            objective="Review the function.",
            implementation_evidence="def f(): return 1"
        )

        self.assertEqual(
            budget.api_requests,
            1
        )

        with self.assertRaises(BudgetExceeded):

            reviewer.review(
                objective="Review the function again.",
                implementation_evidence="def f(): return 1"
            )

        self.assertEqual(
            self.client.responses.create.call_count,
            1
        )

    def test_budget_tracker_mismatch(self):

        budget = TaskBudget(
            limits=DevelopmentLimits(),
            tracker=UsageTracker()
        )

        with self.assertRaises(ValueError):

            create_code_reviewer(
                client=self.client,
                model=MODEL,
                tracker=self.tracker,
                budget=budget
            )

    def test_unsupported_model(self):

        with self.assertRaises(ValueError):

            create_code_reviewer(
                client=self.client,
                model="unsupported-model",
                tracker=self.tracker
            )


if __name__ == "__main__":

    unittest.main()