from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)

from core.review_schemas import ReviewFinding

from orchestration.review_models import ReviewRecord


class ReviewRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True
    )

    task_id: str

    objective: str

    review_round: int = Field(ge=1)

    workspace_digest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    validation_evidence: str = ""

    @field_validator("task_id")
    @classmethod
    def validate_task_id(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Task identifier cannot be empty."
            )

        return value

    @field_validator("objective")
    @classmethod
    def validate_objective(cls, value: str) -> str:

        if not value.strip():
            raise ValueError(
                "Programming objective cannot be empty."
            )

        return value

class RevisionRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True
    )

    review_request: ReviewRequest

    review_record: ReviewRecord

    @model_validator(mode="after")
    def validate_review_context(self):

        request = self.review_request

        record = self.review_record

        if request.task_id != record.task_id:

            raise ValueError(
                "Review task identifiers do not match."
            )

        if request.review_round != record.review_round:

            raise ValueError(
                "Review round numbers do not match."
            )

        if (
            request.workspace_digest
            != record.workspace_digest
        ):

            raise ValueError(
                "Review workspace digests do not match."
            )

        if record.review.decision != "changes_requested":

            raise ValueError(
                "Revision requests require a review "
                "with changes requested."
            )

        return self

    @property
    def blocking_findings(self) -> list[ReviewFinding]:

        return [
            finding
            for finding in self.review_record.review.findings
            if finding.blocking
        ]

    @property
    def advisory_findings(self) -> list[ReviewFinding]:

        return [
            finding
            for finding in self.review_record.review.findings
            if not finding.blocking
        ]

class RevisionResult(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True
    )

    request: RevisionRequest

    developer_response: str

    resulting_workspace_digest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    @property
    def workspace_changed(self) -> bool:

        return (
            self.request.review_request.workspace_digest
            != self.resulting_workspace_digest
        )