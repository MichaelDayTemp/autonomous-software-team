import os
import unittest

from tempfile import TemporaryDirectory

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import DockerExecutor

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget,
    BudgetExceeded
)


@unittest.skipUnless(
    os.environ.get("RUN_DOCKER_TESTS") == "1",
    "Docker integration tests are disabled."
)
class TestAutonomousExecutionIntegration(
    unittest.TestCase
):

    def test_shared_budget_across_execution_methods(self):

        with TemporaryDirectory() as directory:

            workspace = WorkspaceManager(
                directory
            )

            workspace.write_file(
                "solution.py",
                "print('sandbox execution')"
            )

            tracker = UsageTracker()

            budget = TaskBudget(
                limits=DevelopmentLimits(
                    max_executions=2
                ),
                tracker=tracker
            )

            executor = DockerExecutor(
                workspace=workspace,
                budget=budget
            )

            first = executor.run_python(
                path="solution.py"
            )

            self.assertTrue(first.succeeded)

            second = executor.run_harness(
                "print('harness execution')"
            )

            self.assertTrue(second.succeeded)

            self.assertEqual(
                budget.executions,
                2
            )

            with self.assertRaises(BudgetExceeded):

                executor.run_python(
                    path="solution.py"
                )

            self.assertEqual(
                budget.executions,
                2
            )


if __name__ == "__main__":

    unittest.main()