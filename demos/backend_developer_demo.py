import json
import os

from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from agents.backend_developer import (
    create_backend_developer
)

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluator
)


OBJECTIVE = """
Implement a Python function called is_prime(n)
in a file named solution.py.

Requirements:
- n is an integer.
- Return True if n is prime.
- Return False otherwise.
- Integers less than 2 are not prime.
- Use only the Python standard library.
- Do not require user input.

Create meaningful unittest tests in
tests/test_solution.py.

Cover prime numbers, composite numbers, negative
integers, zero, one, and relevant boundary cases.

Run the tests using the available testing tool.

Inspect the actual test results and summarize
your implementation and any remaining issues.
"""


def main():

    project_root = Path(__file__).resolve().parent.parent

    load_dotenv(project_root / ".env")

    model = os.environ.get("OPENAI_MODEL")

    if not model:

        print("OPENAI_MODEL is not configured.")
        return 1

    if not os.environ.get("OPENAI_API_KEY"):

        print("OPENAI_API_KEY is not configured.")
        return 1

    suite_path = (
        project_root
        / "acceptance_suites"
        / "prime_checker.json"
    )

    try:

        suite = AcceptanceSuite.model_validate_json(
            suite_path.read_text(encoding="utf-8")
        )

    except (OSError, ValueError) as error:

        print(f"Invalid acceptance suite: {error}")
        return 1

    print("\n--- Backend Developer Objective ---")
    print(OBJECTIVE)

    print(
        "This demonstration makes paid API requests "
        "and may execute generated Python code inside Docker."
    )

    approval = input(
        "Authorize this development task? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Development task cancelled.")
        return 0

    workspace_parent = project_root / "workspaces"

    workspace_parent.mkdir(
        exist_ok=True,
        mode=0o700
    )

    directory = mkdtemp(
        dir=workspace_parent,
        prefix="backend_developer_"
    )

    workspace = WorkspaceManager(directory)

    tracker = UsageTracker()

    print(f"\nWorkspace: {directory}")

    started = perf_counter()

    try:

        with OpenAI(
            timeout=60.0,
            max_retries=0
        ) as client:

            developer = create_backend_developer(
                client=client,
                model=model,
                tracker=tracker,
                workspace=workspace
            )

            print("\n--- Agent Execution ---")

            result = developer.run(
                objective=OBJECTIVE,
                allow_writes=True
            )

        print("\n--- Agent Final Response ---")
        print(result)

    except (OpenAIError, RuntimeError, ValueError) as error:

        print(f"\nAgent execution failed: {error}")

        print(
            "Partial workspace artifacts have been preserved "
            "for inspection."
        )

        return 1

    finally:

        print("\n--- Agent Usage ---")

        print(
            json.dumps(
                tracker.summary(),
                indent=2
            )
        )

        print(
            f"Agent duration: "
            f"{perf_counter() - started:.2f} seconds"
        )

        print(f"Workspace retained at: {directory}")

    try:

        print("\n--- Generated Workspace ---")

        for entry in workspace.list_files("."):

            print(entry)

        print("\n--- Independent Acceptance Evaluation ---")

        acceptance_started = perf_counter()

        acceptance_executor = DockerExecutor(workspace)

        evaluator = AcceptanceEvaluator(
            acceptance_executor
        )

        acceptance = evaluator.evaluate(suite)

        print(
            acceptance.model_dump_json(indent=2)
        )

        print(
            f"Acceptance cases passed: "
            f"{acceptance.passed_cases}/"
            f"{acceptance.total_cases}"
        )

        print(
            f"Acceptance duration: "
            f"{perf_counter() - acceptance_started:.2f} "
            "seconds"
        )

        if acceptance.status == "passed":

            print(
                "\nThe implementation passed all supplied "
                "independent acceptance cases."
            )

            return 0

        print(
            "\nIndependent acceptance did not pass. "
            "No automatic repair will be attempted."
        )

        return 1

    except (ValueError, RuntimeError, OSError) as error:

        print(f"Evaluation failed: {error}")
        return 1


if __name__ == "__main__":

    raise SystemExit(main())