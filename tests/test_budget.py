import unittest

from dataclasses import replace

from core.usage_tracker import UsageTracker

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget,
    BudgetExceeded
)


class FakeClock:

    def __init__(self):

        self.value = 0.0

    def __call__(self):

        return self.value

    def advance(self, seconds):

        self.value += seconds


class TestTaskBudget(unittest.TestCase):

    def setUp(self):

        self.clock = FakeClock()

        self.tracker = UsageTracker()

        self.limits = DevelopmentLimits(
            max_attempts=3,
            max_api_requests=2,
            max_estimated_cost_usd=0.01,
            max_executions=3,
            max_duration_seconds=10,
            max_unchanged_attempts=2
        )

        self.budget = TaskBudget(
            limits=self.limits,
            tracker=self.tracker,
            clock=self.clock
        )


    def test_invalid_integer_limits(self):

        for field in (
            "max_attempts",
            "max_api_requests",
            "max_executions",
            "max_unchanged_attempts"
        ):

            for value in (0, -1, True, 1.5):

                with self.subTest(
                    field=field,
                    value=value
                ):

                    with self.assertRaises(ValueError):

                        replace(
                            self.limits,
                            **{field: value}
                        )


    def test_invalid_numeric_limits(self):

        for field in (
            "max_estimated_cost_usd",
            "max_duration_seconds"
        ):

            for value in (
                0,
                -1,
                True,
                float("inf"),
                float("nan")
            ):

                with self.subTest(
                    field=field,
                    value=value
                ):

                    with self.assertRaises(ValueError):

                        replace(
                            self.limits,
                            **{field: value}
                        )


    def test_api_request_limit(self):

        self.budget.before_api_request()

        self.budget.before_api_request()

        with self.assertRaises(
            BudgetExceeded
        ) as context:

            self.budget.before_api_request()

        self.assertEqual(
            context.exception.resource,
            "api_requests"
        )

        self.assertEqual(
            self.budget.api_requests,
            2
        )


    def test_execution_limit(self):

        for _ in range(3):

            self.budget.before_execution()

        with self.assertRaises(
            BudgetExceeded
        ) as context:

            self.budget.before_execution()

        self.assertEqual(
            context.exception.resource,
            "executions"
        )

        self.assertEqual(
            self.budget.executions,
            3
        )


    def test_duration_threshold(self):

        self.clock.advance(10)

        with self.assertRaises(
            BudgetExceeded
        ) as context:

            self.budget.check()

        self.assertEqual(
            context.exception.resource,
            "duration"
        )


    def test_cost_threshold(self):

        self.tracker.total_cost = 0.02

        with self.assertRaises(
            BudgetExceeded
        ) as context:

            self.budget.check()

        self.assertEqual(
            context.exception.resource,
            "estimated_cost"
        )


    def test_previous_cost_is_excluded(self):

        self.tracker.total_cost = 1.00

        budget = TaskBudget(
            limits=self.limits,
            tracker=self.tracker,
            clock=self.clock
        )

        self.tracker.total_cost += 0.005

        self.assertAlmostEqual(
            budget.estimated_cost_usd,
            0.005
        )

        budget.check()


    def test_request_limit_does_not_block_execution(self):

        self.budget.before_api_request()

        self.budget.before_api_request()

        self.budget.before_execution()

        self.assertEqual(
            self.budget.executions,
            1
        )


    def test_execution_limit_does_not_block_api(self):

        for _ in range(3):

            self.budget.before_execution()

        self.budget.before_api_request()

        self.assertEqual(
            self.budget.api_requests,
            1
        )


    def test_rejected_operation_is_not_counted(self):

        self.clock.advance(11)

        with self.assertRaises(BudgetExceeded):

            self.budget.before_api_request()

        self.assertEqual(
            self.budget.api_requests,
            0
        )


    def test_summary(self):

        self.budget.before_api_request()

        self.budget.before_execution()

        self.clock.advance(3)

        summary = self.budget.summary()

        self.assertEqual(
            summary["api_requests"],
            1
        )

        self.assertEqual(
            summary["executions"],
            1
        )

        self.assertEqual(
            summary["elapsed_seconds"],
            3
        )

        self.assertEqual(
            summary["estimated_cost_usd"],
            0
        )


if __name__ == "__main__":

    unittest.main()