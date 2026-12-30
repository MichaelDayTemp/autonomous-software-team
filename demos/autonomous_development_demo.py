import os

from pathlib import Path
from tempfile import mkdtemp

from dotenv import load_dotenv
from openai import OpenAI

from agents.backend_developer import (
    create_backend_developer
)

from core.usage_tracker import (
    UsageTracker,
    MODEL_PRICING
)

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.acceptance_evaluator import (
    AcceptanceSuite,
    AcceptanceEvaluator
)

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget
)

from orchestration.development_controller import (
    DevelopmentController
)

from demos.backend_developer_demo import OBJECTIVE


def main() -> int:

    project_root = (
        Path(__file__).resolve().parent.parent
    )

    load_dotenv(project_root / ".env")

    model = os.environ.get("OPENAI_MODEL")

    if model not in MODEL_PRICING:

        print(
            "Configure a supported OPENAI_MODEL."
        )

        return 1

    if not os.environ.get("OPENAI_API_KEY"):

        print("OPENAI_API_KEY is not configured.")

        return 1

    suite_path = (
        project_root
        / "acceptance_suites"
        / "prime_checker.json"
    )

    try:

        suite = AcceptanceSuite.model_validate_json(
            suite_path.read_text(encoding="utf-8")
        )

    except (ValueError, OSError) as error:

        print(f"Invalid acceptance suite: {error}")

        return 1

    limits = DevelopmentLimits(
        max_attempts=4,
        max_api_requests=40,
        max_estimated_cost_usd=0.10,
        max_executions=60,
        max_duration_seconds=300.0,
        max_unchanged_attempts=2
    )

    print("\n--- Autonomous Development Objective ---")

    print(OBJECTIVE)

    print("\n--- Task Limits ---")

    print(f"Model: {model}")

    print(f"Maximum attempts: {limits.max_attempts}")

    print(
        f"API requests: "
        f"{limits.max_api_requests}"
    )

    print(
        f"Estimated cost threshold: "
        f"${limits.max_estimated_cost_usd:.2f}"
    )

    print(
        f"Sandbox executions: "
        f"{limits.max_executions}"
    )

    print(
        f"Duration threshold: "
        f"{limits.max_duration_seconds:.0f} seconds"
    )

    print(
        "\nCost and duration thresholds are checked "
        "between operations and may be exceeded by "
        "an in-flight operation."
    )

    approval = input(
        "\nAuthorize autonomous development? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Task cancelled.")

        return 0

    workspace_parent = project_root / "workspaces"

    workspace_parent.mkdir(
        exist_ok=True,
        mode=0o700
    )

    task_directory = Path(
        mkdtemp(
            prefix="autonomous_task_",
            dir=workspace_parent
        )
    )

    workspace = WorkspaceManager(
        task_directory / "source"
    )

    tracker = UsageTracker()

    budget = TaskBudget(
        limits=limits,
        tracker=tracker
    )

    executor = DockerExecutor(
        workspace=workspace,
        budget=budget
    )

    evaluator = AcceptanceEvaluator(executor)

    print(f"\nTask directory: {task_directory}")

    with OpenAI(
        timeout=60.0,
        max_retries=0
    ) as client:

        developer = create_backend_developer(
            client=client,
            model=model,
            tracker=tracker,
            workspace=workspace,
            executor=executor,
            budget=budget
        )

        controller = DevelopmentController(
            developer=developer,
            evaluator=evaluator,
            workspace=workspace,
            budget=budget
        )

        result = controller.run(
            objective=OBJECTIVE,
            suite=suite,
            allow_writes=True
        )

    report_path = (
        task_directory / "development_result.json"
    )

    report_path.write_text(
        result.model_dump_json(indent=2),
        encoding="utf-8"
    )

    print("\n--- Development History ---")

    for attempt in result.attempts:

        print(f"\nAttempt {attempt.number}")

        if attempt.acceptance is not None:

            print(
                "Acceptance: "
                f"{attempt.acceptance.passed_cases}/"
                f"{attempt.acceptance.total_cases}"
            )

        else:

            print("Acceptance: not completed")

        print(
            f"Requests: {attempt.api_requests}"
        )

        print(
            f"Executions: {attempt.executions}"
        )

        print(
            f"Estimated cost: "
            f"${attempt.estimated_cost_usd:.6f}"
        )

        print(
            f"Duration: "
            f"{attempt.duration_seconds:.2f}s"
        )

        if attempt.error:

            print(f"Error: {attempt.error}")

    print("\n--- Final Task Result ---")

    print(f"Status: {result.status}")

    print(f"Reason: {result.reason}")

    print(f"Attempts: {result.attempt_count}")

    print(f"API requests: {result.api_requests}")

    print(f"Executions: {result.executions}")

    print(f"Input tokens: {result.input_tokens}")

    print(f"Output tokens: {result.output_tokens}")

    print(
        f"Estimated cost: "
        f"${result.estimated_cost_usd:.6f}"
    )

    print(
        f"Duration: "
        f"{result.duration_seconds:.2f}s"
    )

    print(f"Workspace: {workspace.root}")

    print(f"Report: {report_path}")

    return 0 if result.succeeded else 1


if __name__ == "__main__":

    raise SystemExit(main())