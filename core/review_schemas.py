import re

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)


ReviewDecision = Literal[
    "approved",
    "changes_requested",
    "incomplete"
]


ReviewSeverity = Literal[
    "low",
    "medium",
    "high",
    "critical"
]


ReviewCategory = Literal[
    "correctness",
    "security",
    "performance",
    "maintainability",
    "testing",
    "requirements"
]

class ReviewFinding(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    severity: ReviewSeverity

    category: ReviewCategory

    file_path: str | None = Field(
        description=(
            "Workspace-relative path to the affected file, "
            "or null for implementation-wide findings."
        )
    )

    line_number: int | None = Field(
        description=(
            "One-based line number, or null if "
            "the issue is not line-specific."
        )
    )

    description: str = Field(
        description=(
            "Explanation of the defect and its consequences."
        )
    )

    recommendation: str = Field(
        description=(
            "Actionable guidance for addressing the defect."
        )
    )

    blocking: bool = Field(
        description=(
            "Whether the issue must be resolved "
            "before review approval."
        )
    )

    @field_validator("description", "recommendation")
    @classmethod
    def validate_text(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Review finding text cannot be empty."
            )

        return value

    @field_validator("file_path")
    @classmethod
    def validate_file_path(
        cls,
        value: str | None
    ) -> str | None:

        if value is None:
            return None

        parts = value.split("/")

        for part in parts:

            if part in ("", ".", ".."):
                raise ValueError(
                    "Invalid workspace-relative file path."
                )

            if not re.fullmatch(
                r"[A-Za-z0-9_][A-Za-z0-9_.-]*",
                part
            ):
                raise ValueError(
                    "Unsupported file path component."
                )

        return value

    @field_validator("line_number")
    @classmethod
    def validate_line_number(
        cls,
        value: int | None
    ) -> int | None:

        if value is not None and value < 1:
            raise ValueError(
                "Line numbers must be positive."
            )

        return value

    @model_validator(mode="after")
    def validate_consistency(self):

        if (
            self.line_number is not None
            and self.file_path is None
        ):
            raise ValueError(
                "A line number requires a file path."
            )

        if (
            self.severity in ("high", "critical")
            and not self.blocking
        ):
            raise ValueError(
                "High and critical findings must be blocking."
            )

        return self



class CodeReview(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    decision: ReviewDecision

    summary: str = Field(
        description=(
            "Concise explanation of the overall review "
            "decision and any remaining uncertainty."
        )
    )

    findings: list[ReviewFinding] = Field(
        description=(
            "Specific defects and improvement opportunities."
        )
    )

    validation_requirements: list[str] = Field(
        description=(
            "Recommended tests or verification steps."
        )
    )

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Review summary cannot be empty."
            )

        return value

    @field_validator("validation_requirements")
    @classmethod
    def validate_requirements(
        cls,
        value: list[str]
    ) -> list[str]:

        requirements = [
            requirement.strip()
            for requirement in value
        ]

        if any(
            not requirement
            for requirement in requirements
        ):
            raise ValueError(
                "Validation requirements cannot be empty."
            )

        return requirements

    @model_validator(mode="after")
    def validate_decision(self):

        has_blocking_findings = any(
            finding.blocking
            for finding in self.findings
        )

        if (
            self.decision == "approved"
            and has_blocking_findings
        ):
            raise ValueError(
                "An approved review cannot contain "
                "blocking findings."
            )

        if (
            self.decision == "changes_requested"
            and not has_blocking_findings
        ):
            raise ValueError(
                "A request for changes must contain "
                "at least one blocking finding."
            )

        return self

    @property
    def approved(self) -> bool:

        return self.decision == "approved"

    @property
    def blocking_findings(self) -> list[ReviewFinding]:

        return [
            finding
            for finding in self.findings
            if finding.blocking
        ]