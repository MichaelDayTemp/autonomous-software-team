
import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from core.schemas import (
    ProductRequirements,
    FunctionalRequirement
)

from core.conversation_state import (
    ConversationState,
    build_context,
    compare_requirements
)


class TestConversationState(unittest.TestCase):

    def setUp(self):

        self.state = ConversationState()

        self.product = ProductRequirements(
            application_name="Homework Tracker",
            product_overview="Track homework assignments.",
            functional_requirements=[
                FunctionalRequirement(
                    id="FR-001",
                    title="Create assignments",
                    description="Students create assignments.",
                    priority="high",
                    acceptance_criteria=[
                        "Assignments appear in the list."
                    ]
                )
            ],
            non_functional_requirements=[],
            constraints=[],
            acceptance_criteria=[
                "Students can track homework."
            ],
            assumptions=[]
        )

    def test_initial_state(self):

        self.assertEqual(self.state.version, 0)

        self.assertIsNone(
            self.state.current_requirements
        )

    def test_commit(self):

        self.state.commit(
            "Create homework tracker.",
            self.product
        )

        self.assertEqual(self.state.version, 1)

        self.assertEqual(
            self.state.current_requirements,
            self.product
        )

    def test_multiple_revisions(self):

        self.state.commit("Initial request", self.product)

        updated = self.product.model_copy(deep=True)

        updated.application_name = "Student Planner"

        self.state.commit("Rename application", updated)

        self.assertEqual(self.state.version, 2)

        self.assertEqual(
            self.state.current_requirements.application_name,
            "Student Planner"
        )

        self.assertEqual(
            self.state.get_revision(1).requirements.application_name,
            "Homework Tracker"
        )

    def test_snapshot_isolation(self):

        self.state.commit("Initial request", self.product)

        self.product.functional_requirements[0].title = (
            "Modified title"
        )

        self.assertEqual(
            self.state.current_requirements
                .functional_requirements[0].title,
            "Create assignments"
        )

    def test_read_isolation(self):

        self.state.commit("Initial request", self.product)

        retrieved = self.state.current_requirements

        retrieved.application_name = "Modified application"

        self.assertEqual(
            self.state.current_requirements.application_name,
            "Homework Tracker"
        )

    def test_invalid_revision(self):

        with self.assertRaises(ValueError):
            self.state.get_revision(1)

    def test_reset(self):

        self.state.commit("Initial request", self.product)

        self.state.reset()

        self.assertEqual(self.state.version, 0)

        self.assertIsNone(
            self.state.current_requirements
        )

    def test_rollback(self):

        self.state.commit("Initial request", self.product)

        updated = self.product.model_copy(deep=True)

        updated.application_name = "Student Planner"

        self.state.commit("Rename application", updated)

        self.state.rollback(1)

        self.assertEqual(self.state.version, 3)

        self.assertEqual(
            self.state.current_requirements.application_name,
            "Homework Tracker"
        )

        self.assertEqual(
            self.state.get_revision(2).requirements.application_name,
            "Student Planner"
        )

    def test_invalid_rollback(self):

        self.state.commit("Initial request", self.product)

        with self.assertRaises(ValueError):
            self.state.rollback(99)

        self.assertEqual(self.state.version, 1)

    def test_save_and_load(self):

        self.state.commit("Initial request", self.product)

        with TemporaryDirectory() as directory:

            filename = str(
                Path(directory) / "conversation.json"
            )

            self.state.save(filename)

            restored = ConversationState()

            restored.load(filename)

            self.assertEqual(restored.version, 1)

            self.assertEqual(
                restored.current_requirements,
                self.product
            )

            self.assertEqual(
                restored.get_revision(1).user_request,
                "Initial request"
            )

    def test_invalid_load_preserves_state(self):

        self.state.commit("Initial request", self.product)

        with TemporaryDirectory() as directory:

            filename = Path(directory) / "invalid.json"

            filename.write_text(
                '{"revisions": "invalid"}',
                encoding="utf-8"
            )

            with self.assertRaises(ValidationError):

                self.state.load(str(filename))

            self.assertEqual(self.state.version, 1)

            self.assertEqual(
                self.state.current_requirements,
                self.product
            )

    def test_initial_context(self):

        context = json.loads(
            build_context("Create an application.", self.state)
        )

        self.assertEqual(
            context["task"],
            "create_requirements"
        )

        self.assertNotIn(
            "current_requirements",
            context
        )

    def test_revision_context(self):

        self.state.commit("Initial request", self.product)

        context = json.loads(
            build_context("Add offline access.", self.state)
        )

        self.assertEqual(
            context["task"],
            "revise_requirements"
        )

        self.assertEqual(
            context["current_requirements"]["application_name"],
            "Homework Tracker"
        )

        self.assertEqual(
            context["user_request"],
            "Add offline access."
        )

    def test_compare_requirements(self):

        previous = self.product.model_copy(deep=True)

        previous.functional_requirements.append(
            FunctionalRequirement(
                id="FR-002",
                title="Calendar integration",
                description="Synchronize calendar events.",
                priority="medium",
                acceptance_criteria=[
                    "Events synchronize successfully."
                ]
            )
        )

        current = previous.model_copy(deep=True)

        current.functional_requirements[0].priority = "medium"

        current.functional_requirements.pop(1)

        current.functional_requirements.append(
            FunctionalRequirement(
                id="FR-003",
                title="Offline access",
                description="View assignments offline.",
                priority="high",
                acceptance_criteria=[
                    "Assignments load without internet."
                ]
            )
        )

        changes = compare_requirements(
            previous,
            current
        )

        self.assertEqual(changes["added"], ["FR-003"])

        self.assertEqual(changes["removed"], ["FR-002"])

        self.assertEqual(changes["modified"], ["FR-001"])

        self.assertEqual(changes["unchanged"], [])


if __name__ == "__main__":
    unittest.main()
