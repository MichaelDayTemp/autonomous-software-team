import unittest

from pydantic import ValidationError

from core.review_schemas import (
    ReviewFinding,
    CodeReview
)

from orchestration.review_models import ReviewRecord


def make_finding(**overrides):

    data = {
        "severity": "high",
        "category": "correctness",
        "file_path": "solution.py",
        "line_number": 12,
        "description": "Empty inputs cause an exception.",
        "recommendation": "Handle empty inputs explicitly.",
        "blocking": True
    }

    data.update(overrides)

    return ReviewFinding(**data)


def make_review(**overrides):

    data = {
        "decision": "changes_requested",
        "summary": "The implementation requires correction.",
        "findings": [make_finding()],
        "validation_requirements": [
            "Test empty input."
        ]
    }

    data.update(overrides)

    return CodeReview(**data)


class TestReviewFinding(unittest.TestCase):

    def test_valid_finding(self):

        finding = make_finding()

        self.assertEqual(
            finding.severity,
            "high"
        )

        self.assertTrue(finding.blocking)

    def test_invalid_severity(self):

        with self.assertRaises(ValidationError):

            make_finding(severity="urgent")

    def test_invalid_category(self):

        with self.assertRaises(ValidationError):

            make_finding(category="unknown")

    def test_empty_text(self):

        for field in (
            "description",
            "recommendation"
        ):

            with self.subTest(field=field):

                with self.assertRaises(ValidationError):

                    make_finding(**{field: "   "})

    def test_invalid_file_paths(self):

        paths = [
            "",
            ".",
            "/etc/passwd",
            "../solution.py",
            "src/../../solution.py",
            "src//solution.py",
            "src\\solution.py"
        ]

        for path in paths:

            with self.subTest(path=path):

                with self.assertRaises(ValidationError):

                    make_finding(file_path=path)

    def test_valid_nested_file_path(self):

        finding = make_finding(
            file_path="src/parser.py"
        )

        self.assertEqual(
            finding.file_path,
            "src/parser.py"
        )

    def test_invalid_line_numbers(self):

        for line_number in (0, -1, "12", True):

            with self.subTest(line_number=line_number):

                with self.assertRaises(ValidationError):

                    make_finding(
                        line_number=line_number
                    )

    def test_line_number_without_file(self):

        with self.assertRaises(ValidationError):

            make_finding(
                file_path=None,
                line_number=12
            )

    def test_implementation_wide_finding(self):

        finding = make_finding(
            file_path=None,
            line_number=None
        )

        self.assertIsNone(finding.file_path)
        self.assertIsNone(finding.line_number)

    def test_severe_findings_must_block(self):

        for severity in ("high", "critical"):

            with self.subTest(severity=severity):

                with self.assertRaises(ValidationError):

                    make_finding(
                        severity=severity,
                        blocking=False
                    )

    def test_medium_severity_can_block(self):

        finding = make_finding(
            severity="medium",
            blocking=True
        )

        self.assertTrue(finding.blocking)

    def test_unknown_field(self):

        with self.assertRaises(ValidationError):

            make_finding(
                unexpected_field="unexpected"
            )

    def test_invalid_blocking_type(self):

        with self.assertRaises(ValidationError):

            make_finding(blocking="true")


class TestCodeReview(unittest.TestCase):

    def test_approved_review(self):

        review = make_review(
            decision="approved",
            findings=[],
            validation_requirements=[]
        )

        self.assertTrue(review.approved)

    def test_approved_with_advisory_finding(self):

        finding = make_finding(
            severity="low",
            blocking=False
        )

        review = make_review(
            decision="approved",
            findings=[finding]
        )

        self.assertTrue(review.approved)

        self.assertEqual(
            review.blocking_findings,
            []
        )

    def test_approved_with_blocking_finding(self):

        with self.assertRaises(ValidationError):

            make_review(decision="approved")

    def test_changes_requested(self):

        review = make_review()

        self.assertFalse(review.approved)

        self.assertEqual(
            len(review.blocking_findings),
            1
        )

    def test_changes_requested_without_blockers(self):

        with self.assertRaises(ValidationError):

            make_review(findings=[])

    def test_changes_requested_with_only_advice(self):

        finding = make_finding(
            severity="low",
            blocking=False
        )

        with self.assertRaises(ValidationError):

            make_review(findings=[finding])

    def test_incomplete_review(self):

        review = make_review(
            decision="incomplete",
            summary="Insufficient evidence.",
            findings=[],
            validation_requirements=[]
        )

        self.assertFalse(review.approved)

    def test_invalid_decision(self):

        with self.assertRaises(ValidationError):

            make_review(decision="maybe")

    def test_empty_summary(self):

        with self.assertRaises(ValidationError):

            make_review(summary="   ")

    def test_empty_validation_requirement(self):

        with self.assertRaises(ValidationError):

            make_review(
                validation_requirements=["   "]
            )

    def test_blocking_findings_property(self):

        review = make_review(
            findings=[
                make_finding(),
                make_finding(
                    severity="low",
                    blocking=False
                )
            ]
        )

        self.assertEqual(
            len(review.blocking_findings),
            1
        )

    def test_json_round_trip(self):

        review = make_review()

        serialized = review.model_dump_json()

        restored = CodeReview.model_validate_json(
            serialized
        )

        self.assertEqual(review, restored)

    def test_json_schema_generation(self):

        schema = CodeReview.model_json_schema()

        self.assertEqual(
            schema["type"],
            "object"
        )

        self.assertFalse(
            schema["additionalProperties"]
        )

        self.assertEqual(
            set(schema["required"]),
            {
                "decision",
                "summary",
                "findings",
                "validation_requirements"
            }
        )

        finding_schema = schema["$defs"]["ReviewFinding"]

        self.assertFalse(
            finding_schema["additionalProperties"]
        )

        self.assertEqual(
            set(finding_schema["required"]),
            {
                "severity",
                "category",
                "file_path",
                "line_number",
                "description",
                "recommendation",
                "blocking"
            }
        )


class TestReviewRecord(unittest.TestCase):

    def make_record(self, **overrides):

        data = {
            "task_id": "prime_checker",
            "review_round": 1,
            "workspace_digest": "a" * 64,
            "review": make_review()
        }

        data.update(overrides)

        return ReviewRecord(**data)

    def test_valid_record(self):

        record = self.make_record()

        self.assertEqual(
            record.task_id,
            "prime_checker"
        )

        self.assertEqual(
            record.review_round,
            1
        )

    def test_invalid_review_round(self):

        for review_round in (0, -1, "1", True):

            with self.subTest(review_round=review_round):

                with self.assertRaises(ValidationError):

                    self.make_record(
                        review_round=review_round
                    )

    def test_invalid_digest(self):

        digests = [
            "",
            "abc",
            "z" * 64,
            "a" * 63,
            "a" * 65
        ]

        for digest in digests:

            with self.subTest(digest=digest):

                with self.assertRaises(ValidationError):

                    self.make_record(
                        workspace_digest=digest
                    )

    def test_empty_task_id(self):

        with self.assertRaises(ValidationError):

            self.make_record(task_id=" ")

    def test_record_json_round_trip(self):

        record = self.make_record()

        serialized = record.model_dump_json()

        restored = ReviewRecord.model_validate_json(
            serialized
        )

        self.assertEqual(record, restored)


if __name__ == "__main__":

    unittest.main()