import json
import os

from core.review_schemas import CodeReview

from pathlib import Path
from tempfile import mkdtemp

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from agents.backend_developer import (
    create_backend_developer
)

from agents.code_reviewer import (
    create_code_reviewer
)

from core.usage_tracker import (
    UsageTracker,
    MODEL_PRICING
)

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.acceptance_evaluator import (
    AcceptanceEvaluator
)

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits
)

from orchestration.collaborative_controller import (
    CollaborativeDevelopmentController
)

from demos.agent_communication_demo import (
    OBJECTIVE,
    build_acceptance_suite
)


def print_result(result):

    print("\n--- Collaborative Development Result ---")

    print(f"Task: {result.task_id}")

    print(f"Status: {result.status}")

    print(f"Reason: {result.reason}")

    print(f"Succeeded: {result.succeeded}")

    print(f"Development attempts: {result.attempt_count}")

    print(f"Completed reviews: {result.review_count}")

    print(
        "Reviewer invocations:",
        result.review_invocation_count
    )

    print(
        "Reviewer retries:",
        result.review_retry_count
    )

    print(
        "API failures:",
        result.api_failure_count
    )

    print(
        "API retries scheduled:",
        result.api_retries_scheduled
    )

    print(
        f"Review-based revisions: "
        f"{result.review_revision_count}"
    )

    print(
        f"Acceptance-based repairs: "
        f"{result.acceptance_repair_count}"
    )

    print("\n--- Attempt History ---")

    for attempt in result.attempts:

        print(f"\nAttempt {attempt.number}")

        print(f"Action: {attempt.action}")

        print(
            "Developer step limit reached:",
            attempt.agent_step_limit_reached
        )

        if attempt.workspace_digest is not None:

            print(
                "Workspace digest:",
                attempt.workspace_digest[:16] + "..."
            )

        if attempt.review_record is not None:

            review = attempt.review_record.review

            print(
                "Review decision:",
                review.decision
            )

            print(
                "Blocking findings:",
                len(review.blocking_findings)
            )

            print(
                "Review summary:",
                review.summary
            )

        if attempt.acceptance is not None:

            print(
                "Acceptance:",
                f"{attempt.acceptance.passed_cases}/"
                f"{attempt.acceptance.total_cases}"
            )

        else:

            print("Acceptance: not evaluated")

        if attempt.error is not None:

            print(f"Error: {attempt.error}")

        print(
            f"API requests: {attempt.api_requests}"
        )

        print(
            f"Executions: {attempt.executions}"
        )

        print(
            "Estimated cost: "
            f"${attempt.estimated_cost_usd:.6f}"
        )

        print(
            f"Duration: "
            f"{attempt.duration_seconds:.2f}s"
        )

    print("\n--- Total Resource Consumption ---")

    print(f"API requests: {result.api_requests}")

    print(f"Sandbox executions: {result.executions}")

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

    print(
        "\nFinal workspace digest:",
        result.final_workspace_digest
    )


def main(
    *,
    objective=OBJECTIVE,
    suite_factory=build_acceptance_suite,
    recovery_policy=None,
    inject_incomplete=False,
    directory_prefix="collaborative_demo_"
):

    project_root = (
        Path(__file__).resolve().parent.parent
    )

    load_dotenv(project_root / ".env")

    model = os.environ.get("OPENAI_MODEL")

    if model not in MODEL_PRICING:

        print("Configure a supported OPENAI_MODEL.")

        return 1

    if not os.environ.get("OPENAI_API_KEY"):

        print("OPENAI_API_KEY is not configured.")

        return 1

    print("--- Autonomous Collaborative Development ---")

    print(
        "The developer and independent reviewer "
        "will collaboratively implement a programming "
        "objective from an empty workspace."
    )

    print(
        "This demonstration uses paid API requests "
        "and Docker-based execution."
    )

    approval = input(
        "Authorize autonomous collaboration? [y/N]: "
    ).strip().lower()

    if approval != "y":

        print("Demonstration cancelled.")

        return 0

    workspace_parent = project_root / "workspaces"

    workspace_parent.mkdir(
        exist_ok=True,
        mode=0o700
    )

    task_directory = Path(
        mkdtemp(
            prefix=directory_prefix,
            dir=workspace_parent
        )
    )

    workspace = WorkspaceManager(
        task_directory / "source"
    )

    tracker = UsageTracker()

    budget = TaskBudget(
        limits=DevelopmentLimits(
            max_attempts=4,
            max_api_requests=80,
            max_estimated_cost_usd=0.10,
            max_executions=60,
            max_duration_seconds=420.0,
            max_unchanged_attempts=2
        ),
        tracker=tracker
    )

    executor = DockerExecutor(
        workspace=workspace,
        budget=budget
    )

    evaluator = AcceptanceEvaluator(
        executor
    )

    suite = suite_factory()

    try:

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

            revision_developer = create_backend_developer(
                client=client,
                model=model,
                tracker=tracker,
                workspace=workspace,
                executor=executor,
                budget=budget,
                for_review_revision=True
            )

            reviewer = create_code_reviewer(
                client=client,
                model=model,
                tracker=tracker,
                workspace=workspace,
                budget=budget
            )

            if inject_incomplete:

                if (
                    recovery_policy is None
                    or recovery_policy.max_review_retries < 1
                ):

                    raise ValueError(
                        "Injected review failure requires "
                        "review recovery to be enabled."
                    )

                original_review = reviewer.review_workspace

                injection_pending = True

                def review_with_injected_failure(
                    *args,
                    **kwargs
                ):

                    nonlocal injection_pending

                    if injection_pending:

                        injection_pending = False

                        print(
                            "[Fault injection] Simulating "
                            "one incomplete review."
                        )

                        return CodeReview(
                            decision="incomplete",
                            summary=(
                                "Host-injected incomplete review "
                                "for reliability verification."
                            ),
                            findings=[],
                            validation_requirements=[
                                "Perform an independent review."
                            ]
                        )

                    return original_review(
                        *args,
                        **kwargs
                    )

                reviewer.review_workspace = (
                    review_with_injected_failure
                )

            controller = CollaborativeDevelopmentController(
                developer=developer,
                revision_developer=revision_developer,
                reviewer=reviewer,
                evaluator=evaluator,
                workspace=workspace,
                budget=budget,
                recovery_policy=recovery_policy
            )

            result = controller.run(
                objective=objective,
                suite=suite,
                allow_writes=True
            )

        result_path = (
            task_directory
            / "collaborative_result.json"
        )

        result_path.write_text(
            result.model_dump_json(indent=2),
            encoding="utf-8"
        )

        usage_path = (
            task_directory
            / "usage_summary.json"
        )

        usage_path.write_text(
            json.dumps(
                tracker.summary(),
                indent=2
            ),
            encoding="utf-8"
        )

        print_result(result)

        print("\n--- Agent Usage ---")

        print(
            json.dumps(
                tracker.summary(),
                indent=2
            )
        )

        print(
            f"\nGenerated implementation: "
            f"{workspace.root}"
        )

        print(f"Development result: {result_path}")

        print(f"Usage summary: {usage_path}")

        if inject_incomplete:

            if result.review_retry_count < 1:

                print(
                    "Expected review recovery "
                    "was not observed."
                )

                return 1

        return 0 if result.succeeded else 1

    except (
        OpenAIError,
        RuntimeError,
        ValueError,
        OSError
    ) as error:

        print(
            f"\nDemonstration failed: "
            f"{type(error).__name__}: {error}"
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())