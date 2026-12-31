from collections import Counter, defaultdict

from statistics import mean, median

from benchmarks.models import (
    TrialResult,
    BenchmarkSummary
)


def ratio(
    numerator: int | float,
    denominator: int | float
) -> float | None:

    if denominator == 0:

        return None

    return numerator / denominator


def summarize_condition(
    condition: str,
    results: list[TrialResult]
) -> BenchmarkSummary:

    if not results:

        raise ValueError(
            "Cannot summarize an empty trial list."
        )

    if any(
        result.spec.condition.name != condition
        for result in results
    ):

        raise ValueError(
            "Trial conditions do not match."
        )

    total_trials = len(results)

    successful = [
        result
        for result in results
        if result.succeeded
    ]

    evaluated = [
        result
        for result in results
        if (
            result.status in ("passed", "failed")
            and result.held_out is not None
        )
    ]

    failed_trials = sum(
        result.status == "failed"
        for result in results
    )

    infrastructure_errors = sum(
        result.status == "infrastructure_error"
        for result in results
    )

    unevaluated_trials = (
        total_trials - len(evaluated)
    )

    development_results = [
        result.development
        for result in results
        if result.development is not None
    ]

    development_successes = sum(
        result.development_succeeded
        for result in results
    )

    cases_passed = sum(
        result.held_out.passed_cases
        for result in evaluated
    )

    cases_evaluated = sum(
        result.held_out.total_cases
        for result in evaluated
    )

    costs = [
        result.estimated_cost_usd
        for result in results
    ]

    total_cost = sum(costs)

    initial_failed_trials = 0

    recovered_trials = 0

    termination_reasons = Counter()

    for result in results:

        development = result.development

        if development is None:

            termination_reasons[
                result.status
            ] += 1

            continue

        termination_reasons[
            development.status
        ] += 1

        if not development.attempts:

            continue

        initial_evaluation = (
            development.attempts[0].acceptance
        )

        if (
            initial_evaluation is not None
            and initial_evaluation.status == "failed"
        ):

            initial_failed_trials += 1

            if development.succeeded:

                recovered_trials += 1

    return BenchmarkSummary(
        condition=condition,

        total_trials=total_trials,

        successful_trials=len(successful),

        failed_trials=failed_trials,

        unevaluated_trials=unevaluated_trials,

        infrastructure_errors=infrastructure_errors,

        task_success_rate=(
            len(successful) / total_trials
        ),

        evaluation_coverage=(
            len(evaluated) / total_trials
        ),

        development_success_rate=(
            development_successes / total_trials
        ),

        held_out_cases_passed=cases_passed,

        held_out_cases_evaluated=cases_evaluated,

        held_out_case_pass_rate=ratio(
            cases_passed,
            cases_evaluated
        ),

        total_estimated_cost_usd=total_cost,

        mean_estimated_cost_usd=mean(costs),

        cost_per_success_usd=ratio(
            total_cost,
            len(successful)
        ),

        mean_duration_seconds=mean(
            result.duration_seconds
            for result in results
        ),

        median_duration_seconds=median(
            result.duration_seconds
            for result in results
        ),

        mean_development_seconds=(
            mean(
                development.duration_seconds
                for development in development_results
            )
            if development_results
            else None
        ),

        mean_evaluation_seconds=mean(
            result.evaluation_seconds
            for result in results
        ),

        mean_api_requests=mean(
            result.development.api_requests
            if result.development is not None
            else 0
            for result in results
        ),

        mean_input_tokens=mean(
            result.development.input_tokens
            if result.development is not None
            else 0
            for result in results
        ),

        mean_output_tokens=mean(
            result.development.output_tokens
            if result.development is not None
            else 0
            for result in results
        ),

        mean_sandbox_executions=mean(
            (
                result.development.executions
                if result.development is not None
                else 0
            )
            + result.evaluation_executions
            for result in results
        ),

        mean_repair_attempts=mean(
            result.repair_attempts
            for result in results
        ),

        initial_failed_trials=initial_failed_trials,

        recovered_trials=recovered_trials,

        recovery_rate=ratio(
            recovered_trials,
            initial_failed_trials
        ),

        termination_reasons=dict(
            termination_reasons
        )
    )


def summarize_results(
    results: list[TrialResult]
) -> dict:

    groups = defaultdict(list)

    difficulty_groups = defaultdict(list)

    task_groups = defaultdict(list)

    for result in results:

        condition = (
            result.spec.condition.name
        )

        groups[condition].append(result)

        difficulty_groups[
            (condition, result.difficulty)
        ].append(result)

        task_groups[
            (condition, result.spec.task_id)
        ].append(result)

    return {
        "by_condition": {
            condition: summarize_condition(
                condition,
                group
            ).model_dump()

            for condition, group
            in sorted(groups.items())
        },

        "by_difficulty": {
            f"{condition}/{difficulty}":
                summarize_condition(
                    condition,
                    group
                ).model_dump()

            for (condition, difficulty), group
            in sorted(
                difficulty_groups.items()
            )
        },

        "by_task": {
            f"{condition}/{task_id}":
                summarize_condition(
                    condition,
                    group
                ).model_dump()

            for (condition, task_id), group
            in sorted(task_groups.items())
        }
    }