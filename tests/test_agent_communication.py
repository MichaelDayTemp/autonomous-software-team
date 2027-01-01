import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from pydantic import ValidationError

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG,
    REVIEW_REVISION_DEVELOPER_CONFIG
)

from core.review_schemas import (
    CodeReview,
    ReviewFinding
)

from orchestration.review_models import ReviewRecord

from orchestration.communication_models import (
    ReviewRequest,
    RevisionRequest,
    RevisionResult
)

from orchestration.agent_communication import (
    create_review_request,
    execute_review,
    build_revision_objective,
    execute_revision,
    StaleReviewError,
    WorkspaceMismatchError
)

from orchestration.development_controller import (
    workspace_digest
)

from sandbox.workspace_manager import WorkspaceManager


OBJECTIVE = (
    "Implement safe_first(values) in solution.py. "
    "Return None for empty lists. "
    "Do not modify the input list."
)

DEFECTIVE_SOURCE = (
    "def safe_first(values):\n"
    "    return values[0]\n"
)

CORRECT_SOURCE = (
    "def safe_first(values):\n"
    "    if not values:\n"
    "        return None\n"
    "    return values[0]\n"
)


def make_review():

    blocking = ReviewFinding(
        severity="high",
        category="correctness",
        file_path="solution.py",
        line_number=2,
        description="Empty input causes an IndexError.",
        recommendation="Handle empty lists before indexing.",
        blocking=True
    )

    advisory = ReviewFinding(
        severity="low",
        category="maintainability",
        file_path="solution.py",
        line_number=None,
        description="The function lacks a docstring.",
        recommendation="Consider adding a concise docstring.",
        blocking=False
    )

    return CodeReview(
        decision="changes_requested",
        summary="Empty inputs are not handled correctly.",
        findings=[blocking, advisory],
        validation_requirements=[
            "Test empty and nonempty lists."
        ]
    )


class TestAgentCommunication(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        self.workspace = WorkspaceManager(
            self.root / "workspace"
        )

        self.workspace.write_file(
            "solution.py",
            DEFECTIVE_SOURCE
        )

        self.reviewer = Mock()

        self.reviewer.workspace = self.workspace

        self.reviewer.review_workspace.return_value = (
            make_review()
        )

        self.developer = Mock()

        self.developer.workspace = self.workspace

        self.developer.config = (
            REVIEW_REVISION_DEVELOPER_CONFIG
        )

        self.developer.run.return_value = (
            "Implementation revised."
        )

        self.request = create_review_request(
            task_id="safe_first",
            objective=OBJECTIVE,
            review_round=1,
            workspace=self.workspace
        )

    def make_record(self, **overrides):

        data = {
            "task_id": self.request.task_id,
            "review_round": self.request.review_round,
            "workspace_digest": (
                self.request.workspace_digest
            ),
            "review": make_review()
        }

        data.update(overrides)

        return ReviewRecord(**data)

    def make_revision_request(self):

        return RevisionRequest(
            review_request=self.request,
            review_record=self.make_record()
        )

    def test_review_request_creation(self):

        self.assertEqual(
            self.request.task_id,
            "safe_first"
        )

        self.assertEqual(
            self.request.objective,
            OBJECTIVE
        )

        self.assertEqual(
            self.request.workspace_digest,
            workspace_digest(self.workspace)
        )

    def test_invalid_request_fields(self):

        invalid_fields = [
            {"task_id": ""},
            {"objective": "   "},
            {"review_round": 0},
            {"review_round": "1"},
            {"review_round": True},
            {"workspace_digest": "invalid"},
            {"unexpected_field": "invalid"}
        ]

        for overrides in invalid_fields:

            with self.subTest(overrides=overrides):

                data = self.request.model_dump()

                data.update(overrides)

                with self.assertRaises(ValidationError):

                    ReviewRequest.model_validate(data)

    def test_json_round_trip(self):

        request = self.make_revision_request()

        restored = RevisionRequest.model_validate_json(
            request.model_dump_json()
        )

        self.assertEqual(request, restored)

    def test_mismatched_review_metadata(self):

        mismatches = [
            {"task_id": "different_task"},
            {"review_round": 2},
            {"workspace_digest": "b" * 64}
        ]

        for overrides in mismatches:

            with self.subTest(overrides=overrides):

                with self.assertRaises(ValidationError):

                    RevisionRequest(
                        review_request=self.request,
                        review_record=self.make_record(
                            **overrides
                        )
                    )

    def test_non_rejected_review_cannot_request_revision(self):

        for decision in ("approved", "incomplete"):

            with self.subTest(decision=decision):

                review = CodeReview(
                    decision=decision,
                    summary="Review completed.",
                    findings=[],
                    validation_requirements=[]
                )

                with self.assertRaises(ValidationError):

                    RevisionRequest(
                        review_request=self.request,
                        review_record=self.make_record(
                            review=review
                        )
                    )

    def test_blocking_and_advisory_feedback(self):

        request = self.make_revision_request()

        self.assertEqual(
            len(request.blocking_findings),
            1
        )

        self.assertEqual(
            len(request.advisory_findings),
            1
        )

        objective = build_revision_objective(request)

        payload = json.loads(
            objective[objective.index("{"):]
        )

        self.assertEqual(
            payload["original_programming_objective"],
            OBJECTIVE
        )

        feedback = payload["review_feedback"]

        self.assertTrue(
            feedback["blocking_findings"][0]["blocking"]
        )

        self.assertFalse(
            feedback["advisory_findings"][0]["blocking"]
        )

        self.assertEqual(
            feedback["recommended_validation"],
            ["Test empty and nonempty lists."]
        )

    def test_execute_review_preserves_context(self):

        request = create_review_request(
            task_id="safe_first",
            objective=OBJECTIVE,
            review_round=1,
            workspace=self.workspace,
            validation_evidence="Tests not yet executed."
        )

        record = execute_review(
            reviewer=self.reviewer,
            workspace=self.workspace,
            request=request
        )

        self.assertEqual(
            record.task_id,
            request.task_id
        )

        self.assertEqual(
            record.review_round,
            request.review_round
        )

        self.assertEqual(
            record.workspace_digest,
            request.workspace_digest
        )

        self.reviewer.review_workspace.assert_called_once_with(
            objective=OBJECTIVE,
            validation_evidence="Tests not yet executed."
        )

    def test_reviewer_workspace_mismatch(self):

        self.reviewer.workspace = WorkspaceManager(
            self.root / "other_workspace"
        )

        with self.assertRaises(WorkspaceMismatchError):

            execute_review(
                reviewer=self.reviewer,
                workspace=self.workspace,
                request=self.request
            )

        self.reviewer.review_workspace.assert_not_called()

    def test_stale_review_request(self):

        self.workspace.write_file(
            "solution.py",
            CORRECT_SOURCE
        )

        with self.assertRaises(StaleReviewError):

            execute_review(
                reviewer=self.reviewer,
                workspace=self.workspace,
                request=self.request
            )

        self.reviewer.review_workspace.assert_not_called()

    def test_workspace_changes_during_review(self):

        def unexpected_change(**kwargs):

            self.workspace.write_file(
                "solution.py",
                CORRECT_SOURCE
            )

            return make_review()

        self.reviewer.review_workspace.side_effect = (
            unexpected_change
        )

        with self.assertRaises(StaleReviewError):

            execute_review(
                reviewer=self.reviewer,
                workspace=self.workspace,
                request=self.request
            )

    def test_execute_revision(self):

        request = self.make_revision_request()

        def revise(**kwargs):

            self.workspace.write_file(
                "solution.py",
                CORRECT_SOURCE
            )

            return "Corrected empty-list handling."

        self.developer.run.side_effect = revise

        result = execute_revision(
            developer=self.developer,
            workspace=self.workspace,
            request=request,
            allow_writes=True
        )

        self.assertIsInstance(result, RevisionResult)

        self.assertTrue(result.workspace_changed)

        self.assertEqual(
            result.resulting_workspace_digest,
            workspace_digest(self.workspace)
        )

        self.assertEqual(
            result.developer_response,
            "Corrected empty-list handling."
        )

        self.developer.run.assert_called_once_with(
            objective=build_revision_objective(request),
            allow_writes=True
        )

        restored = RevisionResult.model_validate_json(
            result.model_dump_json()
        )

        self.assertEqual(result, restored)

    def test_revision_requires_authorization(self):

        with self.assertRaises(PermissionError):

            execute_revision(
                developer=self.developer,
                workspace=self.workspace,
                request=self.make_revision_request()
            )

        self.developer.run.assert_not_called()

    def test_developer_workspace_mismatch(self):

        self.developer.workspace = WorkspaceManager(
            self.root / "other_workspace"
        )

        with self.assertRaises(WorkspaceMismatchError):

            execute_revision(
                developer=self.developer,
                workspace=self.workspace,
                request=self.make_revision_request(),
                allow_writes=True
            )

        self.developer.run.assert_not_called()

    def test_incorrect_developer_configuration(self):

        self.developer.config = (
            BACKEND_DEVELOPER_CONFIG
        )

        with self.assertRaises(ValueError):

            execute_revision(
                developer=self.developer,
                workspace=self.workspace,
                request=self.make_revision_request(),
                allow_writes=True
            )

        self.developer.run.assert_not_called()

    def test_stale_revision_request(self):

        request = self.make_revision_request()

        self.workspace.write_file(
            "solution.py",
            CORRECT_SOURCE
        )

        with self.assertRaises(StaleReviewError):

            execute_revision(
                developer=self.developer,
                workspace=self.workspace,
                request=request,
                allow_writes=True
            )

        self.developer.run.assert_not_called()

    def test_mutated_nested_review_is_rejected(self):

        request = self.make_revision_request()

        # Pydantic freezing is not recursively enforced.
        request.review_record.review.findings.clear()

        with self.assertRaises(ValidationError):

            execute_revision(
                developer=self.developer,
                workspace=self.workspace,
                request=request,
                allow_writes=True
            )

        self.developer.run.assert_not_called()

    def test_unchanged_revision(self):

        result = execute_revision(
            developer=self.developer,
            workspace=self.workspace,
            request=self.make_revision_request(),
            allow_writes=True
        )

        self.assertFalse(result.workspace_changed)


if __name__ == "__main__":

    unittest.main()