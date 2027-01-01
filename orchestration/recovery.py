from dataclasses import dataclass

from core.api_retry import APIRetryPolicy


@dataclass(frozen=True)
class RecoveryPolicy:

    api_retry: APIRetryPolicy | None = None

    max_review_retries: int = 0

    def __post_init__(self):

        if (
            type(self.max_review_retries) is not int
            or not 0 <= self.max_review_retries <= 3
        ):

            raise ValueError(
                "max_review_retries must be "
                "between 0 and 3."
            )