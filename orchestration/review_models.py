import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)

from core.review_schemas import CodeReview


class ReviewRecord(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    task_id: str

    review_round: int = Field(ge=1)

    workspace_digest: str

    review: CodeReview

    @field_validator("task_id")
    @classmethod
    def validate_task_id(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Task identifier cannot be empty."
            )

        return value

    @field_validator("workspace_digest")
    @classmethod
    def validate_workspace_digest(
        cls,
        value: str
    ) -> str:

        if not re.fullmatch(
            r"[a-f0-9]{64}",
            value
        ):
            raise ValueError(
                "Workspace digest must be a valid "
                "SHA-256 hexadecimal digest."
            )

        return value