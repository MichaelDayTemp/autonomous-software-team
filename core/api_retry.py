import math

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import sleep
from typing import Callable

from openai import APIConnectionError, APIStatusError, OpenAIError

from orchestration.budget import (
    TaskBudget,
    BudgetExceeded
)


@dataclass(frozen=True)
class APIRetryPolicy:

    max_retries: int = 2

    initial_delay_seconds: float = 0.5

    max_delay_seconds: float = 8.0

    def __post_init__(self):

        if (
            type(self.max_retries) is not int
            or not 0 <= self.max_retries <= 5
        ):
            raise ValueError(
                "max_retries must be between 0 and 5."
            )

        for value in (
            self.initial_delay_seconds,
            self.max_delay_seconds
        ):
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    "Retry delays must be finite "
                    "and nonnegative."
                )

        if (
            self.initial_delay_seconds
            > self.max_delay_seconds
        ):
            raise ValueError(
                "Initial delay exceeds maximum delay."
            )


TEMPORARY_RATE_LIMIT_CODES = {
    "rate_limit_exceeded",
    "slow_down"
}


def is_retryable_api_error(
    error: OpenAIError
) -> bool:

    if isinstance(error, APIConnectionError):

        # Includes APITimeoutError.
        return True

    if not isinstance(error, APIStatusError):

        return False

    headers = error.response.headers

    if (
        headers.get("x-should-retry", "")
        .lower() == "false"
    ):
        return False

    status = error.status_code

    if status == 429:

        # Conservative allowlist: unknown quota or billing
        # errors are not automatically retried.
        return (
            error.code
            in TEMPORARY_RATE_LIMIT_CODES
        )

    return (
        status == 408
        or 500 <= status <= 599
    )


def retry_after_seconds(
    error: OpenAIError
) -> float:

    if not isinstance(error, APIStatusError):

        return 0.0

    headers = error.response.headers

    def parse_number(value):

        try:

            number = float(value)

            if math.isfinite(number) and number >= 0:
                return number

        except (TypeError, ValueError):

            pass

        return None

    milliseconds = parse_number(
        headers.get("retry-after-ms")
    )

    if milliseconds is not None:

        return milliseconds / 1000

    raw = headers.get("retry-after")

    seconds = parse_number(raw)

    if seconds is not None:

        return seconds

    if raw:

        try:

            date = parsedate_to_datetime(raw)

            if date.tzinfo is None:
                date = date.replace(
                    tzinfo=timezone.utc
                )

            return max(
                0.0,
                (
                    date
                    - datetime.now(timezone.utc)
                ).total_seconds()
            )

        except (
            TypeError,
            ValueError,
            OverflowError
        ):

            pass

    return 0.0


def request_with_retry(
    request: Callable,
    *,
    budget: TaskBudget | None,
    policy: APIRetryPolicy | None,
    history: list[dict],
    sleeper: Callable[[float], None] = sleep
):

    max_retries = (
        policy.max_retries
        if policy is not None
        else 0
    )

    for attempt in range(max_retries + 1):

        if budget is not None:

            budget.before_api_request()

        try:

            return request()

        except OpenAIError as error:

            retryable = is_retryable_api_error(
                error
            )

            event = {
                "request_attempt": attempt + 1,
                "error_type": type(error).__name__,
                "status_code": getattr(
                    error,
                    "status_code",
                    None
                ),
                "retryable": retryable,
                "retry_scheduled": False,
                "delay_seconds": 0.0
            }

            history.append(event)

            if (
                not retryable
                or attempt >= max_retries
            ):

                raise

            delay = max(
                min(
                    policy.max_delay_seconds,
                    policy.initial_delay_seconds
                    * (2 ** attempt)
                ),
                retry_after_seconds(error)
            )

            # Never shorten a provider-required delay.
            # Stop if it exceeds our retry policy.
            if delay > policy.max_delay_seconds:

                raise

            if budget is not None:

                budget.check()

                if (
                    budget.api_requests
                    >= budget.limits.max_api_requests
                ):

                    raise BudgetExceeded(
                        "api_requests"
                    ) from error

                remaining = (
                    budget.limits.max_duration_seconds
                    - budget.elapsed_seconds
                )

                if delay >= remaining:

                    raise BudgetExceeded(
                        "duration"
                    ) from error

            event["retry_scheduled"] = True

            event["delay_seconds"] = delay

            sleeper(delay)

    raise RuntimeError(
        "Unexpected API retry state."
    )