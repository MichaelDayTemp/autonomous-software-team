import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG,
    REVIEW_REVISION_DEVELOPER_CONFIG,
    WORKSPACE_REVIEWER_CONFIG
)

from agents.code_reviewer import InvalidReviewOutput

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluator
)

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits
)

from orchestration.recovery import RecoveryPolicy

from orchestration.collaborative_controller import (
    CollaborativeDevelopmentController
)

from test_collaborative_controller import (
    OBJECTIVE,
    CORRECT_SOURCE,
    approved_review
)


@unittest.skipUnless(
    os.environ.get("RUN_DOCKER_TESTS") == "1",
    "Docker integration tests are disabled."
)
class TestCollaborativeRecoveryIntegration(
    unittest.TestCase
):

    def test_recovered_review_followed_by_real_acceptance(self):

        with TemporaryDirectory() as directory:

            workspace = WorkspaceManager(
                Path(directory) / "source"
            )

            tracker = UsageTracker()

            budget = TaskBudget(
                limits=DevelopmentLimits(),
                tracker=tracker
            )

            executor = DockerExecutor(
                workspace=workspace,
                budget=budget
            )

            evaluator = AcceptanceEvaluator(
                executor
            )

            def make_agent(config):

                agent = Mock()

                agent.config = config

                agent.workspace = workspace

                agent.runner = SimpleNamespace(
                    tracker=tracker,
                    budget=budget,
                    tool_history=[],
                    api_retry_history=[],
                    api_retry_policy=None
                )

                return agent

            developer = make_agent(
                BACKEND_DEVELOPER_CONFIG
            )

            revision_developer = make_agent(
                REVIEW_REVISION_DEVELOPER_CONFIG
            )

            reviewer = make_agent(
                WORKSPACE_REVIEWER_CONFIG
            )

            def develop(**kwargs):

                workspace.write_file(
                    "solution.py",
                    CORRECT_SOURCE
                )

                return "Implementation completed."

            developer.run.side_effect = develop

            reviewer.review_workspace.side_effect = [
                InvalidReviewOutput(
                    "Injected review failure."
                ),
                approved_review()
            ]

            suite = AcceptanceSuite.model_validate({
                "task_id": "safe_first",
                "module": "solution",
                "function": "safe_first",
                "cases": [
                    {
                        "id": "empty",
                        "args": [[]],
                        "expected": None
                    },
                    {
                        "id": "nonempty",
                        "args": [[4, 5, 6]],
                        "expected": 4
                    }
                ]
            })

            controller = (
                CollaborativeDevelopmentController(
                    developer=developer,
                    revision_developer=revision_developer,
                    reviewer=reviewer,
                    evaluator=evaluator,
                    workspace=workspace,
                    budget=budget,
                    recovery_policy=RecoveryPolicy(
                        max_review_retries=1
                    )
                )
            )

            result = controller.run(
                objective=OBJECTIVE,
                suite=suite,
                allow_writes=True
            )

            self.assertTrue(result.succeeded)

            self.assertEqual(
                result.review_retry_count,
                1
            )

            self.assertEqual(
                result.attempt_count,
                1
            )

            self.assertEqual(
                result.attempts[0]
                .acceptance.passed_cases,
                2
            )

            self.assertEqual(
                result.executions,
                2
            )

            self.assertEqual(
                result.api_requests,
                0
            )


if __name__ == "__main__":

    unittest.main()