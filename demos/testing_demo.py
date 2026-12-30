
from pathlib import Path
from tempfile import TemporaryDirectory

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.test_executor import TestExecutor

from tools.testing_tools import TestingToolRegistry

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluator
)


def main():

    project_root = Path(__file__).resolve().parent.parent

    workspace_parent = project_root / "workspaces"

    workspace_parent.mkdir(
        exist_ok=True,
        mode=0o700
    )

    suite_path = (
        project_root
        / "acceptance_suites"
        / "calculator.json"
    )

    suite = AcceptanceSuite.model_validate_json(
        suite_path.read_text(encoding="utf-8")
    )

    with TemporaryDirectory(
        dir=workspace_parent,
        prefix="testing_demo_"
    ) as directory:

        workspace = WorkspaceManager(directory)

        executor = DockerExecutor(workspace)

        test_executor = TestExecutor(executor)

        registry = TestingToolRegistry(
            test_executor
        )

        evaluator = AcceptanceEvaluator(executor)

        # Deliberately incorrect implementation.
        workspace.write_file(
            "calculator.py",
            "def add(a, b):\n"
            "    return a - b\n"
        )

        # Deliberately incorrect developer test.
        workspace.write_file(
            "tests/test_calculator.py",
            "import unittest\n"
            "from calculator import add\n\n"
            "class CalculatorTests(unittest.TestCase):\n"
            "    def test_add(self):\n"
            "        self.assertEqual(add(2, 3), -1)\n"
        )

        print("\n--- Incorrect implementation ---")

        unit_result = registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=True
        )

        print("Developer test result:")
        print(unit_result)

        acceptance = evaluator.evaluate(suite)

        print(
            "Acceptance result:",
            acceptance.status
        )

        print(
            "Acceptance cases passed:",
            acceptance.passed_cases,
            "/",
            acceptance.total_cases
        )

        # Correct the source code AND the developer test.
        workspace.write_file(
            "calculator.py",
            "def add(a, b):\n"
            "    return a + b\n"
        )

        workspace.write_file(
            "tests/test_calculator.py",
            "import unittest\n"
            "from calculator import add\n\n"
            "class CalculatorTests(unittest.TestCase):\n"
            "    def test_add(self):\n"
            "        self.assertEqual(add(2, 3), 5)\n"
        )

        print("\n--- Corrected implementation ---")

        unit_result = registry.execute(
            name="run_tests",
            arguments="{}",
            allow_writes=True
        )

        print("Developer test result:")
        print(unit_result)

        acceptance = evaluator.evaluate(suite)

        print(
            "Acceptance result:",
            acceptance.status
        )

        print(
            "Acceptance cases passed:",
            acceptance.passed_cases,
            "/",
            acceptance.total_cases
        )


if __name__ == "__main__":
    main()
