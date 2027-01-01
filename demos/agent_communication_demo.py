import json
import os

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
    AcceptanceSuite,
    AcceptanceEvaluator
)

from orchestration.budget import (
    TaskBudget,
    DevelopmentLimits
)

from orchestration.communication_models import (
    RevisionRequest
)

from orchestration.agent_communication import (
    create_review_request,
    execute_review,
    execute_revision
)

from orchestration.development_controller import (
    workspace_digest
)


OBJECTIVE = """
Implement a Python function named safe_first(values)
in solution.py.

Requirements:

- Return the first element when the input list is nonempty.
- Return None when the input list is empty.
- Do not modify the input list.
- Support arbitrary Python objects.
- Use only the Python standard library.
"""


DEFECTIVE_SOURCE = """
def safe_first(values):
    return values[0]
""".lstrip()


def build_acceptance_suite():

    return AcceptanceSuite.model_validate({
        "task_id": "safe_first",
        "module": "solution",
        "function": "safe_first",

        "cases": [
            {
                "id": "empty",
                "args": [[]],
                "expected": None
            },
            {
                "id": "integers",
                "args": [[1, 2, 3]],
                "expected": 1
            },
            {
                "id": "nested_object",
                "args": [[{"name": "example"}, 2]],
                "expected": {"name": "example"}
            }
        ]
    })


def main():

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

    print("--- Developer-Reviewer Communication Demo ---")

    print(
        "This demonstration uses paid API requests "
        "and Docker-based code execution."
    )

    approval = input(
        "Authorize review and developer revision? [y/N]: "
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
            prefix="communication_demo_",
            dir=workspace_parent
        )
    )

    workspace = WorkspaceManager(
        task_directory / "source"
    )

    workspace.write_file(
        "solution.py",
        DEFECTIVE_SOURCE
    )

    tracker = UsageTracker()

    budget = TaskBudget(
        limits=DevelopmentLimits(
            max_api_requests=40,
            max_estimated_cost_usd=0.10,
            max_executions=40,
            max_duration_seconds=300.0
        ),
        tracker=tracker
    )

    executor = DockerExecutor(
        workspace=workspace,
        budget=budget
    )

    evaluator = AcceptanceEvaluator(executor)

    suite = build_acceptance_suite()

    history = {
        "task_id": suite.task_id,
        "objective": OBJECTIVE,
        "status": "incomplete",
        "communications": []
    }

    def record(message_type, message):

        history["communications"].append({
            "message_type": message_type,
            "payload": message.model_dump(mode="json")
        })

    try:

        # 1. Establish initial implementation correctness.

        initial_evaluation = evaluator.evaluate(suite)

        history["initial_acceptance"] = {
            "status": initial_evaluation.status,
            "passed_cases": initial_evaluation.passed_cases,
            "total_cases": initial_evaluation.total_cases
        }

        print(
            "\nInitial acceptance:",
            initial_evaluation.passed_cases,
            "/",
            initial_evaluation.total_cases
        )

        if (
            initial_evaluation.status != "failed"
            or initial_evaluation.passed_cases != 2
        ):

            raise RuntimeError(
                "The initial defective implementation "
                "did not produce the expected result."
            )

        with OpenAI(
            timeout=60.0,
            max_retries=0
        ) as client:

            reviewer = create_code_reviewer(
                client=client,
                model=model,
                tracker=tracker,
                workspace=workspace,
                budget=budget
            )

            developer = create_backend_developer(
                client=client,
                model=model,
                tracker=tracker,
                workspace=workspace,
                executor=executor,
                budget=budget,
                for_review_revision=True
            )

            # 2. Review the initial implementation.

            review_request = create_review_request(
                task_id=suite.task_id,
                objective=OBJECTIVE,
                review_round=1,
                workspace=workspace
            )

            record("review_request", review_request)

            first_review = execute_review(
                reviewer=reviewer,
                workspace=workspace,
                request=review_request
            )

            record("review_record", first_review)

            print("\n--- Initial Review ---")

            print(
                first_review.model_dump_json(indent=2)
            )

            if (
                first_review.review.decision
                != "changes_requested"
            ):

                raise RuntimeError(
                    "Reviewer did not request "
                    "correction of the defective source."
                )

            # 3. Communicate review feedback.

            revision_request = RevisionRequest(
                review_request=review_request,
                review_record=first_review
            )

            record(
                "revision_request",
                revision_request
            )

            print("\n--- Developer Revision ---")

            revision_result = execute_revision(
                developer=developer,
                workspace=workspace,
                request=revision_request,
                allow_writes=True
            )

            record(
                "revision_result",
                revision_result
            )

            print(
                revision_result.developer_response
            )

            print(
                "Workspace changed:",
                revision_result.workspace_changed
            )

            if not revision_result.workspace_changed:

                raise RuntimeError(
                    "Developer did not modify "
                    "the defective implementation."
                )

            # 4. Review the corrected implementation.

            second_request = create_review_request(
                task_id=suite.task_id,
                objective=OBJECTIVE,
                review_round=2,
                workspace=workspace
            )

            if (
                second_request.workspace_digest
                != revision_result.resulting_workspace_digest
            ):

                raise RuntimeError(
                    "Workspace changed after revision."
                )

            record("review_request", second_request)

            second_review = execute_review(
                reviewer=reviewer,
                workspace=workspace,
                request=second_request
            )

            record("review_record", second_review)

            print("\n--- Revised Implementation Review ---")

            print(
                second_review.model_dump_json(indent=2)
            )

        # 5. Independently evaluate the revised software.

        before_evaluation = workspace_digest(workspace)

        final_evaluation = evaluator.evaluate(suite)

        after_evaluation = workspace_digest(workspace)

        history["final_acceptance"] = {
            "status": final_evaluation.status,
            "passed_cases": final_evaluation.passed_cases,
            "total_cases": final_evaluation.total_cases
        }

        history["final_workspace_digest"] = after_evaluation

        consistent_revision = (
            before_evaluation
            == after_evaluation
            == second_review.workspace_digest
            == revision_result.resulting_workspace_digest
        )

        passed = (
            second_review.review.approved
            and final_evaluation.succeeded
            and consistent_revision
        )

        history["status"] = (
            "passed" if passed else "failed"
        )

        print(
            "\nFinal acceptance:",
            final_evaluation.passed_cases,
            "/",
            final_evaluation.total_cases
        )

        print(
            "Final reviewer decision:",
            second_review.review.decision
        )

        print(
            "Revision integrity verified:",
            consistent_revision
        )

        print(
            "Result:",
            "PASS" if passed else "FAIL"
        )

        return 0 if passed else 1

    except (
        OpenAIError,
        RuntimeError,
        ValueError,
        OSError
    ) as error:

        history["status"] = "error"

        history["error"] = str(error)

        print(f"\nDemonstration failed: {error}")

        return 1

    finally:

        history["usage"] = tracker.summary()

        history["budget"] = budget.summary()

        report_path = (
            task_directory
            / "communication_history.json"
        )

        report_path.write_text(
            json.dumps(history, indent=2),
            encoding="utf-8"
        )

        print("\n--- Usage Summary ---")

        print(
            json.dumps(
                tracker.summary(),
                indent=2
            )
        )

        print("\n--- Budget Summary ---")

        print(
            json.dumps(
                budget.summary(),
                indent=2
            )
        )

        print(f"\nCommunication history: {report_path}")


if __name__ == "__main__":

    raise SystemExit(main())