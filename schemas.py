
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)


class FunctionalRequirement(BaseModel):

    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        description="Unique identifier, such as FR-001."
    )

    title: str = Field(
        description="Short title for the requirement."
    )

    description: str = Field(
        description="Detailed functional requirement."
    )

    priority: Literal["low", "medium", "high"]

    acceptance_criteria: list[str] = Field(
        description="Testable completion conditions."
    )

    @field_validator("id", "title", "description")
    @classmethod
    def validate_text(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError("Text cannot be empty.")

        return value

    @field_validator("acceptance_criteria")
    @classmethod
    def validate_criteria(
        cls,
        value: list[str]
    ) -> list[str]:

        if not value or any(
            not item.strip() for item in value
        ):
            raise ValueError(
                "Non-empty acceptance criteria are required."
            )

        return value


class ProductRequirements(BaseModel):

    model_config = ConfigDict(extra="forbid")

    application_name: str = Field(
        description="A concise application name."
    )

    product_overview: str = Field(
        description="Brief description of the application."
    )

    functional_requirements: list[FunctionalRequirement]

    non_functional_requirements: list[str]

    constraints: list[str]

    acceptance_criteria: list[str]

    assumptions: list[str]

    @field_validator("application_name", "product_overview")
    @classmethod
    def validate_text(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError("Text cannot be empty.")

        return value

    @field_validator("functional_requirements")
    @classmethod
    def validate_requirements(
        cls,
        value: list[FunctionalRequirement]
    ) -> list[FunctionalRequirement]:

        if not value:
            raise ValueError(
                "At least one functional requirement is required."
            )

        return value

    @field_validator("acceptance_criteria")
    @classmethod
    def validate_criteria(
        cls,
        value: list[str]
    ) -> list[str]:

        if not value or any(
            not item.strip() for item in value
        ):
            raise ValueError(
                "Non-empty acceptance criteria are required."
            )

        return value

    @model_validator(mode="after")
    def validate_unique_ids(self):

        ids = [
            requirement.id
            for requirement in self.functional_requirements
        ]

        if len(ids) != len(set(ids)):
            raise ValueError(
                "Requirement IDs must be unique."
            )

        return self

class RequirementRevision(BaseModel):

    model_config = ConfigDict(extra="forbid")

    version: int

    user_request: str

    requirements: ProductRequirements


class ConversationSnapshot(BaseModel):

    model_config = ConfigDict(extra="forbid")

    revisions: list[RequirementRevision]

    @model_validator(mode="after")
    def validate_versions(self):

        versions = [
            revision.version
            for revision in self.revisions
        ]

        expected = list(
            range(1, len(self.revisions) + 1)
        )

        if versions != expected:
            raise ValueError(
                "Revision versions must be sequential."
            )

        return self


class Ticket(BaseModel):

    model_config = ConfigDict(extra="forbid")

    id: str

    requirement_id: str

    title: str

    description: str

    priority: Literal["low", "medium", "high"]

    acceptance_criteria: list[str]

    assigned_to: Literal[
        "unassigned",
        "architect",
        "backend_developer",
        "frontend_developer",
        "qa_tester",
        "code_reviewer"
    ]

    status: Literal[
        "open",
        "in_progress",
        "completed"
    ]
