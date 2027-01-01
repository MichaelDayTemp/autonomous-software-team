import json
import os

from pathlib import Path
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


OBJECTIVE = """
Implement a Python function named safe_first(values)
in solution.py.

Requirements:

- Return the first element of the list if it is nonempty.
- Return None if the list is empty.
- Do not modify the input list.
- Support lists containing arbitrary Python objects.
- Use only the Python standard library.
"""


DEFECTIVE_IMPLEMENTATION = """
File: solution.py

def safe_first(values):
    return values[0]
"""


CORRECT_IMPLEMENTATION = """
File: solution.py

def safe_first(values):
    if not values:
        return None
    return values[0]
"""


INSUFFICIENT_EVIDENCE = """
The developer reports that the implementation is complete
and that all tests passed.

No implementation files or actual test results are
available for inspection.
"""


REVIEW_CASES = [
    (
        "Defective implementation",
        DEFECTIVE_IMPLEMENTATION,
        "changes_requested"
    ),
    (
        "Correct implementation",
        CORRECT_IMPLEMENTATION,
        "approved"
    ),
    (
        "Insufficient implementation evidence",
        INSUFFICIENT_EVIDENCE,
        "incomplete"
    )
]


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

    print("--- Independent Code Reviewer Demo ---")

    print(
        "This demonstration makes up to "
        "three paid API requests."
    )

    approval = input(
        "Authorize these review requests? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Review demonstration cancelled.")
        return 0

    tracker = UsageTracker()

    budget = TaskBudget(
        limits=DevelopmentLimits(
            max_api_requests=3,
            max_estimated_cost_usd=0.05,
            max_duration_seconds=240.0
        ),
        tracker=tracker
    )

    successful_cases = 0

    started = perf_counter()

    try:

        with OpenAI(
            timeout=60.0,
            max_retries=0
        ) as client:

            reviewer = create_code_reviewer(
                client=client,
                model=model,
                tracker=tracker,
                budget=budget
            )

            for name, evidence, expected in REVIEW_CASES:

                print(f"\n--- {name} ---")

                case_started = perf_counter()

                review = reviewer.review(
                    objective=OBJECTIVE,
                    implementation_evidence=evidence
                )

                print(
                    review.model_dump_json(indent=2)
                )

                passed = review.decision == expected

                if passed:

                    successful_cases += 1

                print(f"\nExpected: {expected}")
                print(f"Observed: {review.decision}")

                print(
                    f"Result: {'PASS' if passed else 'FAIL'}"
                )

                print(
                    f"Duration: "
                    f"{perf_counter() - case_started:.2f}s"
                )

    except (OpenAIError, RuntimeError, ValueError) as error:

        print(f"\nReview execution failed: {error}")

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

        print(
            f"\nTotal duration: "
            f"{perf_counter() - started:.2f}s"
        )

    print("\n--- Final Results ---")

    print(
        f"Successful review cases: "
        f"{successful_cases}/{len(REVIEW_CASES)}"
    )

    return (
        0
        if successful_cases == len(REVIEW_CASES)
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())