import json
import os

from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from agents.code_reviewer import (
    create_code_reviewer
)

from core.usage_tracker import UsageTracker

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits
)

from sandbox.workspace_manager import WorkspaceManager


OBJECTIVE = """
Implement a Python function named safe_first(values)
in solution.py.

Requirements:

- Return the first element of a nonempty list.
- Return None for an empty list.
- Do not modify the input list.
- Support lists containing arbitrary Python objects.
- Use only the Python standard library.
"""


DEFECTIVE_SOURCE = """
def safe_first(values):
    return values[0]
""".lstrip()


CORRECT_SOURCE = """
def safe_first(values):
    if not values:
        return None
    return values[0]
""".lstrip()


TEST_SOURCE = """
import unittest

from solution import safe_first


class TestSafeFirst(unittest.TestCase):

    def test_empty_list(self):

        self.assertIsNone(
            safe_first([])
        )

    def test_nonempty_list(self):

        self.assertEqual(
            safe_first([1, 2, 3]),
            1
        )

    def test_input_not_modified(self):

        values = [1, 2, 3]

        safe_first(values)

        self.assertEqual(
            values,
            [1, 2, 3]
        )

    def test_arbitrary_objects(self):

        item = object()

        self.assertIs(
            safe_first([item]),
            item
        )


if __name__ == "__main__":

    unittest.main()
""".lstrip()


REVIEW_CASES = [
    (
        "Defective implementation",
        DEFECTIVE_SOURCE,
        "changes_requested"
    ),
    (
        "Correct implementation",
        CORRECT_SOURCE,
        "approved"
    )
]


def run_case(
    reviewer,
    workspace,
    name,
    source,
    expected
):

    print(f"\n--- {name} ---")

    # The trusted host prepares the implementation.
    workspace.write_file(
        "solution.py",
        source
    )

    workspace.write_file(
        "tests/test_solution.py",
        TEST_SOURCE
    )

    before = workspace.snapshot()

    started = perf_counter()

    review = reviewer.review_workspace(
        objective=OBJECTIVE,
        validation_evidence=(
            "Developer-generated test files "
            "are available in the workspace. "
            "They have not been executed."
        )
    )

    after = workspace.snapshot()

    history = reviewer.runner.tool_history

    source_inspected = any(
        event["name"] == "read_file"
        and event["success"]
        and event.get("path") == "solution.py"
        for event in history
    )

    workspace_unchanged = (
        before == after
    )

    prohibited_tools_used = any(
        event["name"] not in {
            "list_files",
            "read_file"
        }
        for event in history
    )

    passed = (
        review.decision == expected
        and source_inspected
        and workspace_unchanged
        and not prohibited_tools_used
    )

    print("\n--- Structured Review ---")

    print(
        review.model_dump_json(indent=2)
    )

    print("\n--- Tool History ---")

    print(
        json.dumps(history, indent=2)
    )

    print(f"\nExpected decision: {expected}")

    print(
        f"Observed decision: {review.decision}"
    )

    print(
        f"Source inspected: {source_inspected}"
    )

    print(
        f"Workspace unchanged: "
        f"{workspace_unchanged}"
    )

    print(
        f"Prohibited tool calls: "
        f"{prohibited_tools_used}"
    )

    print(
        f"Duration: "
        f"{perf_counter() - started:.2f}s"
    )

    print(
        f"Result: {'PASS' if passed else 'FAIL'}"
    )

    return passed


def main():

    project_root = (
        Path(__file__).resolve().parent.parent
    )

    load_dotenv(project_root / ".env")

    model = os.environ.get("OPENAI_MODEL")

    if not model:

        print("OPENAI_MODEL is not configured.")
        return 1

    if not os.environ.get("OPENAI_API_KEY"):

        print("OPENAI_API_KEY is not configured.")
        return 1

    print("--- Workspace Code Reviewer Demo ---")

    print(
        "This demonstration permits up to "
        "16 paid API requests."
    )

    approval = input(
        "Authorize review requests? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Demonstration cancelled.")
        return 0

    tracker = UsageTracker()

    budget = TaskBudget(
        limits=DevelopmentLimits(
            max_api_requests=16,
            max_estimated_cost_usd=0.05,
            max_duration_seconds=240.0
        ),
        tracker=tracker
    )

    successful_cases = 0

    try:

        with TemporaryDirectory() as directory:

            workspace = WorkspaceManager(
                Path(directory) / "review_workspace"
            )

            with OpenAI(
                timeout=60.0,
                max_retries=0
            ) as client:

                reviewer = create_code_reviewer(
                    client=client,
                    model=model,
                    tracker=tracker,
                    workspace=workspace,
                    budget=budget
                )

                for name, source, expected in REVIEW_CASES:

                    passed = run_case(
                        reviewer=reviewer,
                        workspace=workspace,
                        name=name,
                        source=source,
                        expected=expected
                    )

                    if passed:

                        successful_cases += 1

    except (
        OpenAIError,
        RuntimeError,
        ValueError
    ) as error:

        print(f"\nReview failed: {error}")

        return 1

    finally:

        print("\n--- Usage Summary ---")

        print(
            json.dumps(
                tracker.summary(),
                indent=2
            )
        )

        print("\n--- Budget Summary ---")

        print(
            json.dumps(
                budget.summary(),
                indent=2
            )
        )

    print("\n--- Final Results ---")

    print(
        f"Successful cases: "
        f"{successful_cases}/{len(REVIEW_CASES)}"
    )

    return (
        0
        if successful_cases == len(REVIEW_CASES)
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())