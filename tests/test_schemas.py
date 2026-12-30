
import unittest

from pydantic import ValidationError

from core.schemas import (
    ProductRequirements,
    FunctionalRequirement
)


class TestProductRequirements(unittest.TestCase):

    def setUp(self):

        self.valid_data = {
            "application_name": "Homework Tracker",
            "product_overview": (
                "An application for tracking homework."
            ),
            "functional_requirements": [
                {
                    "id": "FR-001",
                    "title": "Create assignments",
                    "description": (
                        "Students can create assignments."
                    ),
                    "priority": "high",
                    "acceptance_criteria": [
                        "A new assignment appears in the list."
                    ]
                }
            ],
            "non_functional_requirements": [
                "Support mobile browsers."
            ],
            "constraints": [],
            "acceptance_criteria": [
                "Students can manage assignments."
            ],
            "assumptions": []
        }

    def test_valid_requirements(self):

        product = ProductRequirements.model_validate(
            self.valid_data
        )

        self.assertEqual(
            product.application_name,
            "Homework Tracker"
        )

        self.assertEqual(
            len(product.functional_requirements),
            1
        )

    def test_missing_field(self):

        del self.valid_data["application_name"]

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_invalid_type(self):

        self.valid_data["functional_requirements"] = 123

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_extra_field(self):

        self.valid_data["implementation_code"] = "print(1)"

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_empty_application_name(self):

        self.valid_data["application_name"] = "   "

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_empty_functional_requirements(self):

        self.valid_data["functional_requirements"] = []

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_nested_requirement(self):

        product = ProductRequirements.model_validate(
            self.valid_data
        )

        requirement = product.functional_requirements[0]

        self.assertIsInstance(
            requirement,
            FunctionalRequirement
        )

        self.assertEqual(requirement.id, "FR-001")
        self.assertEqual(requirement.priority, "high")

    def test_invalid_priority(self):

        self.valid_data[
            "functional_requirements"
        ][0]["priority"] = "urgent"

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_duplicate_requirement_ids(self):

        duplicate = self.valid_data[
            "functional_requirements"
        ][0].copy()

        self.valid_data[
            "functional_requirements"
        ].append(duplicate)

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_empty_acceptance_criteria(self):

        self.valid_data[
            "functional_requirements"
        ][0]["acceptance_criteria"] = []

        with self.assertRaises(ValidationError):

            ProductRequirements.model_validate(
                self.valid_data
            )

    def test_serialization_round_trip(self):

        original = ProductRequirements.model_validate(
            self.valid_data
        )

        serialized = original.model_dump_json()

        restored = ProductRequirements.model_validate_json(
            serialized
        )

        self.assertEqual(original, restored)


if __name__ == "__main__":
    unittest.main()
