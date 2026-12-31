import json
import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from unittest.mock import Mock

from benchmarks.models import (
    BenchmarkCondition
)

from benchmarks.runner import (
    BenchmarkRunner,
    build_trial_schedule
)

from benchmarks.task_catalog import (
    make_task
)

from core.usage_tracker import (
    MODEL_PRICING
)


@unittest.skipUnless(
    os.environ.get("RUN_DOCKER_TESTS") == "1",
    "Docker integration tests are disabled."
)
class TestBenchmarkIntegration(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.root = Path(
            self.directory.name
        )

        self.client = Mock()

        self.model = next(
            iter(MODEL_PRICING)
        )

        self.task = make_task(
            task_id="double",
            difficulty="easy",
            function="double",
            requirements=(
                "Given an integer n, return 2 * n."
            ),
            development_cases=[
                ([2], 4)
            ],
            held_out_cases=[
                ([7], 14)
            ]
        )

    def make_response(
        self,
        index,
        name=None,
        arguments=None,
        text=""
    ):

        output = []

        if name is not None:

            output.append(
                SimpleNamespace(
                    type="function_call",
                    name=name,
                    arguments=json.dumps(
                        arguments
                    ),
                    call_id=f"call_{index}"
                )
            )

        return SimpleNamespace(
            id=f"response_{index}",

            status="completed",

            output=output,

            output_text=text,

            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=50
            )
        )

    def make_runner(self):

        return BenchmarkRunner(
            client=self.client,
            model=self.model,
            output_directory=self.root / "experiment"
        )

    def make_spec(self, attempts=1):

        condition = BenchmarkCondition(
            name=(
                "single_attempt"
                if attempts == 1
                else "autonomous_repair"
            ),

            max_attempts=attempts
        )

        return build_trial_schedule(
            [self.task],
            [condition],
            repetitions=1
        )[0]

    def test_complete_benchmark_trial(self):

        self.client.responses.create.side_effect = [

            self.make_response(
                1,
                name="write_file",
                arguments={
                    "path": "solution.py",
                    "content": (
                        "def double(n):\n"
                        "    return n * 2\n"
                    )
                }
            ),

            self.make_response(
                2,
                text="Implementation completed."
            )
        ]

        runner = self.make_runner()

        result = runner.run_trial(
            self.make_spec(),
            self.task
        )

        self.assertTrue(
            result.development_succeeded
        )

        self.assertTrue(
            result.succeeded
        )

        self.assertEqual(
            result.development.api_requests,
            2
        )

        self.assertEqual(
            result.development.executions,
            1
        )

        self.assertEqual(
            result.evaluation_executions,
            1
        )

        self.assertEqual(
            self.client.responses.create.call_count,
            2
        )

    def test_real_acceptance_driven_repair(self):

        self.client.responses.create.side_effect = [

            self.make_response(
                1,
                name="write_file",
                arguments={
                    "path": "solution.py",
                    "content": (
                        "def double(n):\n"
                        "    return n\n"
                    )
                }
            ),

            self.make_response(
                2,
                text="Initial implementation complete."
            ),

            self.make_response(
                3,
                name="write_file",
                arguments={
                    "path": "solution.py",
                    "content": (
                        "def double(n):\n"
                        "    return n * 2\n"
                    )
                }
            ),

            self.make_response(
                4,
                text="Implementation repaired."
            )
        ]

        runner = self.make_runner()

        result = runner.run_trial(
            self.make_spec(attempts=4),
            self.task
        )

        self.assertTrue(result.succeeded)

        self.assertEqual(
            result.development.attempt_count,
            2
        )

        self.assertEqual(
            result.development.attempts[0]
            .acceptance.status,
            "failed"
        )

        self.assertEqual(
            result.development.attempts[1]
            .acceptance.status,
            "passed"
        )

        self.assertEqual(
            result.development.executions,
            2
        )

        self.assertEqual(
            result.evaluation_executions,
            1
        )

        self.assertEqual(
            self.client.responses.create.call_count,
            4
        )

    def test_held_out_detects_hard_coded_solution(self):

        self.client.responses.create.side_effect = [

            self.make_response(
                1,
                name="write_file",
                arguments={
                    "path": "solution.py",
                    "content": (
                        "def double(n):\n"
                        "    return 4\n"
                    )
                }
            ),

            self.make_response(
                2,
                text="Implementation completed."
            )
        ]

        runner = self.make_runner()

        result = runner.run_trial(
            self.make_spec(),
            self.task
        )

        self.assertTrue(
            result.development_succeeded
        )

        self.assertFalse(
            result.succeeded
        )

        self.assertEqual(
            result.status,
            "failed"
        )

        self.assertEqual(
            result.held_out.passed_cases,
            0
        )

        self.assertEqual(
            self.client.responses.create.call_count,
            2
        )


if __name__ == "__main__":

    unittest.main()