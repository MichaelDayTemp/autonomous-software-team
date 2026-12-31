import argparse
import csv
import json
import os
import platform
import subprocess

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

from dotenv import load_dotenv
from openai import OpenAI

from core.usage_tracker import (
    MODEL_PRICING
)

from sandbox.docker_executor import (
    DockerExecutor
)

from orchestration.budget import (
    DevelopmentLimits
)

from benchmarks.task_catalog import (
    build_task_catalog
)

from benchmarks.runner import (
    BenchmarkRunner,
    DEFAULT_CONDITIONS,
    build_trial_schedule,
    write_json_report
)

from benchmarks.statistics import (
    summarize_results
)


def positive_integer(value: str) -> int:

    number = int(value)

    if number < 1:

        raise argparse.ArgumentTypeError(
            "Value must be a positive integer."
        )

    return number


def positive_cost(value: str) -> float:

    import math

    number = float(value)

    if not math.isfinite(number) or number <= 0:

        raise argparse.ArgumentTypeError(
            "Value must be finite and positive."
        )

    return number


def parse_arguments(argv=None):

    parser = argparse.ArgumentParser(
        description=(
            "Evaluate the autonomous backend developer."
        )
    )

    parser.add_argument(
        "--repetitions",
        type=positive_integer,
        default=1
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    parser.add_argument(
        "--task",
        action="append",
        default=[]
    )

    parser.add_argument(
        "--difficulty",
        choices=[
            "easy",
            "medium",
            "hard"
        ]
    )

    parser.add_argument(
        "--condition",
        choices=[
            "single_attempt",
            "autonomous_repair",
            "both"
        ],
        default="both"
    )

    parser.add_argument(
        "--max-experiment-cost",
        type=positive_cost,
        default=1.0
    )

    parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    return parser.parse_args(argv)


def git_metadata(
    project_root: Path
) -> dict:

    try:

        commit = subprocess.check_output(
            [
                "git",
                "rev-parse",
                "HEAD"
            ],
            cwd=project_root,
            text=True,
            timeout=5
        ).strip()

        changes = subprocess.check_output(
            [
                "git",
                "status",
                "--porcelain"
            ],
            cwd=project_root,
            text=True,
            timeout=5
        ).strip()

        return {
            "commit": commit,
            "working_tree_dirty": bool(changes)
        }

    except (
        OSError,
        subprocess.SubprocessError
    ):

        return {
            "commit": None,
            "working_tree_dirty": None
        }


def write_trial_csv(
    path: Path,
    results
) -> None:

    fields = [
        "trial_id",
        "task_id",
        "difficulty",
        "condition",
        "repetition",
        "model",
        "status",
        "development_status",
        "development_attempts",
        "held_out_passed",
        "held_out_total",
        "api_requests",
        "input_tokens",
        "output_tokens",
        "development_executions",
        "evaluation_executions",
        "estimated_cost_usd",
        "development_seconds",
        "evaluation_seconds",
        "duration_seconds"
    ]

    with path.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for result in results:

            development = result.development

            held_out = result.held_out

            writer.writerow({
                "trial_id": result.spec.trial_id,

                "task_id": result.spec.task_id,

                "difficulty": result.difficulty,

                "condition": (
                    result.spec.condition.name
                ),

                "repetition": (
                    result.spec.repetition
                ),

                "model": result.model,

                "status": result.status,

                "development_status": (
                    development.status
                    if development
                    else None
                ),

                "development_attempts": (
                    development.attempt_count
                    if development
                    else None
                ),

                "held_out_passed": (
                    held_out.passed_cases
                    if held_out
                    else None
                ),

                "held_out_total": (
                    held_out.total_cases
                    if held_out
                    else None
                ),

                "api_requests": (
                    development.api_requests
                    if development
                    else None
                ),

                "input_tokens": (
                    development.input_tokens
                    if development
                    else None
                ),

                "output_tokens": (
                    development.output_tokens
                    if development
                    else None
                ),

                "development_executions": (
                    development.executions
                    if development
                    else None
                ),

                "evaluation_executions": (
                    result.evaluation_executions
                ),

                "estimated_cost_usd": (
                    result.estimated_cost_usd
                ),

                "development_seconds": (
                    development.duration_seconds
                    if development
                    else None
                ),

                "evaluation_seconds": (
                    result.evaluation_seconds
                ),

                "duration_seconds": (
                    result.duration_seconds
                )
            })


def main(argv=None) -> int:

    args = parse_arguments(argv)

    project_root = (
        Path(__file__).resolve().parent.parent
    )

    load_dotenv(project_root / ".env")

    tasks = build_task_catalog()

    if args.task:

        known_ids = {
            task.task_id
            for task in tasks
        }

        unknown_ids = (
            set(args.task) - known_ids
        )

        if unknown_ids:

            print(
                f"Unknown tasks: {sorted(unknown_ids)}"
            )

            return 1

        tasks = [
            task
            for task in tasks
            if task.task_id in args.task
        ]

    if args.difficulty:

        tasks = [
            task
            for task in tasks
            if task.difficulty == args.difficulty
        ]

    conditions = list(
        DEFAULT_CONDITIONS
    )

    if args.condition != "both":

        conditions = [
            condition
            for condition in conditions
            if condition.name == args.condition
        ]

    if not tasks:

        print("No tasks match the selection.")

        return 1

    schedule = build_trial_schedule(
        tasks=tasks,
        conditions=conditions,
        repetitions=args.repetitions,
        seed=args.seed
    )

    limits = DevelopmentLimits()

    print("\n--- Benchmark Plan ---")

    print(f"Tasks: {len(tasks)}")

    print(f"Conditions: {len(conditions)}")

    print(f"Repetitions: {args.repetitions}")

    print(f"Total trials: {len(schedule)}")

    print(f"Schedule seed: {args.seed}")

    print(
        "Experiment estimated cost threshold: "
        f"${args.max_experiment_cost:.2f}"
    )

    print(
        "Per-trial estimated development threshold: "
        f"${limits.max_estimated_cost_usd:.2f}"
    )

    print(
        "Cost thresholds are estimates and may "
        "be exceeded by in-flight requests."
    )

    for index, spec in enumerate(
        schedule,
        start=1
    ):

        print(
            f"{index:03d}. {spec.trial_id}"
        )

    if args.dry_run:

        print(
            "\nDry run complete. "
            "No API or Docker execution performed."
        )

        return 0

    model = os.environ.get(
        "OPENAI_MODEL"
    )

    if model not in MODEL_PRICING:

        print(
            "Configure a supported OPENAI_MODEL."
        )

        return 1

    if not os.environ.get("OPENAI_API_KEY"):

        print(
            "OPENAI_API_KEY is not configured."
        )

        return 1

    print(f"\nModel: {model}")

    approval = input(
        "Authorize the benchmark? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Benchmark cancelled.")

        return 0

    output_parent = (
        project_root
        / "workspaces"
        / "benchmarks"
    )

    output_parent.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    experiment_directory = Path(
        mkdtemp(
            prefix="experiment_",
            dir=output_parent
        )
    )

    task_map = {
        task.task_id: task
        for task in tasks
    }

    manifest = {
        "schema_version": 1,

        "created_at": (
            datetime.now(timezone.utc).isoformat()
        ),

        "model": model,

        "model_pricing": (
            MODEL_PRICING[model]
        ),

        "python_version": (
            platform.python_version()
        ),

        "platform": platform.platform(),

        "sandbox_image": DockerExecutor.IMAGE,

        "repository": git_metadata(project_root),

        "seed": args.seed,

        "repetitions": args.repetitions,

        "development_limits": asdict(limits),

        "experiment_cost_threshold": (
            args.max_experiment_cost
        ),

        "held_out_policy": {
            "max_duration_seconds": 180,
            "max_executions": "one_per_case",
            "feedback_to_developer": False
        },

        "conditions": [
            condition.model_dump()
            for condition in conditions
        ],

        "tasks": [
            task.model_dump(mode="json")
            for task in tasks
        ],

        "schedule": [
            spec.model_dump()
            for spec in schedule
        ]
    }

    write_json_report(
        experiment_directory / "manifest.json",
        json.dumps(
            manifest,
            indent=2,
            default=str
        )
    )

    results = []

    stop_reason = "completed"

    print(
        f"\nExperiment directory: "
        f"{experiment_directory}"
    )

    try:

        with OpenAI(
            timeout=60.0,
            max_retries=0
        ) as client:

            for spec in schedule:

                spent = sum(
                    result.estimated_cost_usd
                    for result in results
                )

                remaining = (
                    args.max_experiment_cost - spent
                )

                if remaining <= 0:

                    stop_reason = (
                        "experiment_cost_threshold"
                    )

                    break

                from dataclasses import replace

                trial_limits = replace(
                    limits,

                    max_estimated_cost_usd=min(
                        remaining,
                        limits.max_estimated_cost_usd
                    )
                )

                runner = BenchmarkRunner(
                    client=client,
                    model=model,
                    output_directory=(
                        experiment_directory
                    ),
                    base_limits=trial_limits
                )

                print(
                    f"\n--- Trial "
                    f"{len(results) + 1}/"
                    f"{len(schedule)} ---"
                )

                print(spec.trial_id)

                result = runner.run_trial(
                    spec,
                    task_map[spec.task_id]
                )

                results.append(result)

                print(
                    f"Status: {result.status}"
                )

                if result.held_out is not None:

                    print(
                        "Held-out acceptance: "
                        f"{result.held_out.passed_cases}/"
                        f"{result.held_out.total_cases}"
                    )

                print(
                    f"Estimated cost: "
                    f"${result.estimated_cost_usd:.6f}"
                )

                if result.status == "infrastructure_error":

                    stop_reason = "infrastructure_error"

                    break

                if (
                    result.development is None
                    or result.development.status
                    == "agent_error"
                ):

                    stop_reason = "agent_error"

                    break

    except KeyboardInterrupt:

        stop_reason = "interrupted"

    except Exception as error:

        stop_reason = (
            f"unexpected_error:{type(error).__name__}"
        )

        raise

    finally:

        summaries = summarize_results(
            results
        )

        report = {
            "stop_reason": stop_reason,

            "scheduled_trials": len(schedule),

            "recorded_trials": len(results),

            "unrecorded_trials": (
                len(schedule) - len(results)
            ),

            "total_estimated_cost_usd": sum(
                result.estimated_cost_usd
                for result in results
            ),

            "statistics": summaries
        }

        write_json_report(
            experiment_directory / "summary.json",
            json.dumps(report, indent=2)
        )

        write_trial_csv(
            experiment_directory / "trials.csv",
            results
        )

        print("\n--- Experiment Summary ---")

        print(
            json.dumps(
                report,
                indent=2
            )
        )

        print(
            f"\nReports saved to: "
            f"{experiment_directory}"
        )

    return 0 if stop_reason == "completed" else 1


if __name__ == "__main__":

    raise SystemExit(main())