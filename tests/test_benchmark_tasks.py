import unittest

from pydantic import ValidationError

from benchmarks.models import (
    BenchmarkTask,
    BenchmarkCondition
)

from benchmarks.task_catalog import (
    build_task_catalog,
    make_task
)

from benchmarks.runner import (
    DEFAULT_CONDITIONS,
    build_trial_schedule
)


class TestBenchmarkTasks(unittest.TestCase):

    def setUp(self):

        self.tasks = build_task_catalog()

        self.conditions = list(
            DEFAULT_CONDITIONS
        )

    def test_catalog_contains_nine_tasks(self):

        self.assertEqual(
            len(self.tasks),
            9
        )

    def test_task_ids_are_unique(self):

        ids = [
            task.task_id
            for task in self.tasks
        ]

        self.assertEqual(
            len(ids),
            len(set(ids))
        )

    def test_difficulty_distribution(self):

        for difficulty in (
            "easy",
            "medium",
            "hard"
        ):

            with self.subTest(
                difficulty=difficulty
            ):

                count = sum(
                    task.difficulty == difficulty
                    for task in self.tasks
                )

                self.assertEqual(
                    count,
                    3
                )

    def test_acceptance_case_counts(self):

        for task in self.tasks:

            with self.subTest(
                task=task.task_id
            ):

                self.assertEqual(
                    len(
                        task.development_suite.cases
                    ),
                    6
                )

                self.assertEqual(
                    len(
                        task.held_out_suite.cases
                    ),
                    6
                )

    def test_catalog_serialization_round_trip(self):

        for task in self.tasks:

            restored = (
                BenchmarkTask.model_validate_json(
                    task.model_dump_json()
                )
            )

            self.assertEqual(
                restored,
                task
            )

    def test_rejects_overlapping_inputs(self):

        with self.assertRaises(ValidationError):

            make_task(
                task_id="example",
                difficulty="easy",
                function="example",
                requirements="Return the argument.",
                development_cases=[
                    ([1], 1)
                ],
                held_out_cases=[
                    ([1], 1)
                ]
            )

    def test_rejects_duplicate_inputs(self):

        with self.assertRaises(ValidationError):

            make_task(
                task_id="example",
                difficulty="easy",
                function="example",
                requirements="Return the argument.",
                development_cases=[
                    ([1], 1),
                    ([1], 1)
                ],
                held_out_cases=[
                    ([2], 2)
                ]
            )

    def test_rejects_invalid_task_id(self):

        with self.assertRaises(ValidationError):

            make_task(
                task_id="../example",
                difficulty="easy",
                function="example",
                requirements="Return the argument.",
                development_cases=[
                    ([1], 1)
                ],
                held_out_cases=[
                    ([2], 2)
                ]
            )

    def test_rejects_invalid_condition(self):

        with self.assertRaises(ValidationError):

            BenchmarkCondition(
                name="../example",
                max_attempts=1
            )

    def test_trial_schedule_size(self):

        schedule = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=3
        )

        self.assertEqual(
            len(schedule),
            54
        )

    def test_trial_ids_are_unique(self):

        schedule = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=3
        )

        ids = [
            trial.trial_id
            for trial in schedule
        ]

        self.assertEqual(
            len(ids),
            len(set(ids))
        )

    def test_schedule_is_reproducible(self):

        first = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=2,
            seed=42
        )

        second = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=2,
            seed=42
        )

        self.assertEqual(
            first,
            second
        )

    def test_different_seed_changes_order(self):

        first = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=2,
            seed=42
        )

        second = build_trial_schedule(
            self.tasks,
            self.conditions,
            repetitions=2,
            seed=100
        )

        self.assertNotEqual(
            first,
            second
        )

        self.assertEqual(
            {trial.trial_id for trial in first},
            {trial.trial_id for trial in second}
        )

    def test_rejects_zero_repetitions(self):

        with self.assertRaises(ValueError):

            build_trial_schedule(
                self.tasks,
                self.conditions,
                repetitions=0
            )

    def test_rejects_duplicate_tasks(self):

        with self.assertRaises(ValueError):

            build_trial_schedule(
                [
                    self.tasks[0],
                    self.tasks[0]
                ],
                self.conditions,
                repetitions=1
            )

    def test_rejects_duplicate_conditions(self):

        with self.assertRaises(ValueError):

            build_trial_schedule(
                self.tasks,
                [
                    self.conditions[0],
                    self.conditions[0]
                ],
                repetitions=1
            )


if __name__ == "__main__":

    unittest.main()