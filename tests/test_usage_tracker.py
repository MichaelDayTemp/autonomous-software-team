
import unittest

from core.usage_tracker import calculate_cost, UsageTracker


class TestCalculateCost(unittest.TestCase):

    def test_luna_cost(self):
        cost = calculate_cost(
            "gpt-6-luna",
            1_000_000,
            1_000_000
        )

        self.assertAlmostEqual(cost, 0.95)

    def test_small_request(self):
        cost = calculate_cost(
            "gpt-6-luna",
            500,
            1000
        )

        self.assertAlmostEqual(cost, 0.00055)

    def test_zero_tokens(self):
        cost = calculate_cost(
            "gpt-6-luna",
            0,
            0
        )

        self.assertEqual(cost, 0.0)

    def test_invalid_model(self):
        with self.assertRaises(ValueError):
            calculate_cost("invalid-model", 100, 100)

    def test_negative_tokens(self):
        with self.assertRaises(ValueError):
            calculate_cost("gpt-6-luna", -100, 100)

    def test_accumulated_usage(self):
        tracker = UsageTracker()

        tracker.record(
            "gpt-6-luna",
            500,
            1000,
            agent_name="product_manager"
        )

        tracker.record(
            "gpt-6-luna",
            1000,
            2000,
            agent_name="architect"
        )

        self.assertEqual(tracker.request_count, 2)
        self.assertEqual(tracker.total_input_tokens, 1500)
        self.assertEqual(tracker.total_output_tokens, 3000)
        self.assertAlmostEqual(tracker.total_cost, 0.00165)

    def test_per_agent_usage(self):
        tracker = UsageTracker()

        tracker.record(
            "gpt-6-luna",
            500,
            1000,
            agent_name="product_manager"
        )

        tracker.record(
            "gpt-6-luna",
            1000,
            2000,
            agent_name="architect"
        )

        tracker.record(
            "gpt-6-luna",
            500,
            1000,
            agent_name="product_manager"
        )

        agents = tracker.summary()["agents"]

        # Verify product manager usage
        pm = agents["product_manager"]

        self.assertEqual(pm["requests"], 2)
        self.assertEqual(pm["input_tokens"], 1000)
        self.assertEqual(pm["output_tokens"], 2000)
        self.assertAlmostEqual(
            pm["estimated_cost_usd"], 0.0011
        )

        # Verify architect usage
        architect = agents["architect"]

        self.assertEqual(architect["requests"], 1)
        self.assertEqual(architect["input_tokens"], 1000)
        self.assertEqual(architect["output_tokens"], 2000)
        self.assertAlmostEqual(
            architect["estimated_cost_usd"], 0.0011
        )

        # Verify aggregate usage
        self.assertEqual(tracker.request_count, 3)
        self.assertEqual(tracker.total_input_tokens, 2000)
        self.assertEqual(tracker.total_output_tokens, 4000)
        self.assertAlmostEqual(tracker.total_cost, 0.0022)


if __name__ == "__main__":
    unittest.main()
