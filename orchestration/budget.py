import math

from dataclasses import dataclass
from time import monotonic
from typing import Callable

from core.usage_tracker import UsageTracker


class BudgetExceeded(RuntimeError):

    def __init__(self, resource: str):

        self.resource = resource

        super().__init__(
            f"Task budget exhausted: {resource}"
        )


@dataclass(frozen=True)
class DevelopmentLimits:

    max_attempts: int = 4

    max_api_requests: int = 40

    max_estimated_cost_usd: float = 0.10

    max_executions: int = 60

    max_duration_seconds: float = 300.0

    max_unchanged_attempts: int = 2

    def __post_init__(self):

        integer_limits = (
            self.max_attempts,
            self.max_api_requests,
            self.max_executions,
            self.max_unchanged_attempts
        )

        for value in integer_limits:

            if type(value) is not int or value < 1:

                raise ValueError(
                    "Integer limits must be positive."
                )

        numeric_limits = (
            self.max_estimated_cost_usd,
            self.max_duration_seconds
        )

        for value in numeric_limits:

            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value <= 0
            ):

                raise ValueError(
                    "Numeric limits must be finite "
                    "and positive."
                )


class TaskBudget:

    def __init__(
        self,
        limits: DevelopmentLimits,
        tracker: UsageTracker,
        clock: Callable[[], float] = monotonic
    ):

        self.limits = limits

        self.tracker = tracker

        self._clock = clock

        self._started = clock()

        self._initial_cost = tracker.total_cost

        self.api_requests = 0

        self.executions = 0

    @property
    def elapsed_seconds(self) -> float:

        return self._clock() - self._started

    @property
    def estimated_cost_usd(self) -> float:

        return (
            self.tracker.total_cost
            - self._initial_cost
        )

    def check(self) -> None:

        if (
            self.elapsed_seconds
            >= self.limits.max_duration_seconds
        ):

            raise BudgetExceeded("duration")

        if (
            self.estimated_cost_usd
            >= self.limits.max_estimated_cost_usd
        ):

            raise BudgetExceeded("estimated_cost")

    def before_api_request(self) -> None:

        self.check()

        if (
            self.api_requests
            >= self.limits.max_api_requests
        ):

            raise BudgetExceeded("api_requests")

        self.api_requests += 1

    def before_execution(self) -> None:

        self.check()

        if (
            self.executions
            >= self.limits.max_executions
        ):

            raise BudgetExceeded("executions")

        self.executions += 1

    def summary(self) -> dict:

        return {
            "api_requests": self.api_requests,
            "executions": self.executions,
            "estimated_cost_usd": (
                self.estimated_cost_usd
            ),
            "elapsed_seconds": (
                self.elapsed_seconds
            )
        }