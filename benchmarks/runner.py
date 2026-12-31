import random

from dataclasses import replace

from pathlib import Path
from time import monotonic

from agents.backend_developer import (
    create_backend_developer
)

from core.usage_tracker import UsageTracker

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionError,
    InfrastructureFailure
)

from evaluation.acceptance_evaluator import (
    AcceptanceEvaluator,
    AcceptanceEvaluation,
    AcceptanceSuite
)

from orchestration.budget import (
    DevelopmentLimits,
    TaskBudget,
    BudgetExceeded
)

from orchestration.development_controller import (
    DevelopmentController,
    workspace_digest
)

from benchmarks.models import (
    BenchmarkTask,
    BenchmarkCondition,
    TrialSpec,
    TrialResult
)


DEFAULT_CONDITIONS = (
    BenchmarkCondition(
        name="single_attempt",
        max_attempts=1
    ),

    BenchmarkCondition(
        name="autonomous_repair",
        max_attempts=4
    )
)


def build_trial_schedule(
    tasks: list[BenchmarkTask],
    conditions: list[BenchmarkCondition],
    repetitions: int,
    seed: int = 42
) -> list[TrialSpec]:

    if type(repetitions) is not int or repetitions < 1:

        raise ValueError(
            "Repetitions must be a positive integer."
        )

    if not tasks or not conditions:

        raise ValueError(
            "Tasks and conditions cannot be empty."
        )

    task_ids = [
        task.task_id
        for task in tasks
    ]

    condition_names = [
        condition.name
        for condition in conditions
    ]

    if len(task_ids) != len(set(task_ids)):

        raise ValueError(
            "Benchmark task IDs must be unique."
        )

    if len(condition_names) != len(set(condition_names)):

        raise ValueError(
            "Condition names must be unique."
        )

    schedule = []

    for task in tasks:

        for condition in conditions:

            for repetition in range(
                1,
                repetitions + 1
            ):

                trial_id = (
                    f"{task.task_id}"
                    f"__{condition.name}"
                    f"__r{repetition:03d}"
                )

                schedule.append(
                    TrialSpec(
                        trial_id=trial_id,
                        task_id=task.task_id,
                        condition=condition,
                        repetition=repetition
                    )
                )

    generator = random.Random(seed)

    generator.shuffle(schedule)

    return schedule


def validate_held_out_evaluation(
    evaluation: AcceptanceEvaluation,
    suite: AcceptanceSuite
) -> None:

    expected_ids = [
        case.id
        for case in suite.cases
    ]

    observed_ids = [
        case.case_id
        for case in evaluation.results
    ]

    actual_passed = sum(
        case.status == "passed"
        for case in evaluation.results
    )

    if (
        evaluation.task_id != suite.task_id
        or evaluation.total_cases != len(suite.cases)
        or evaluation.passed_cases != actual_passed
        or observed_ids != expected_ids
        or evaluation.status == "incomplete"
    ):

        raise InfrastructureFailure(
            "Held-out evaluation is incomplete "
            "or inconsistent."
        )

    if any(
        case.execution.status == "infrastructure_error"
        for case in evaluation.results
    ):

        raise InfrastructureFailure(
            "Held-out infrastructure failed."
        )

    expected_status = (
        "passed"
        if actual_passed == len(suite.cases)
        else "failed"
    )

    if evaluation.status != expected_status:

        raise InfrastructureFailure(
            "Held-out evaluation status is inconsistent."
        )


def write_json_report(
    path: Path,
    content: str
) -> None:

    temporary_path = path.with_suffix(
        ".json.tmp"
    )

    temporary_path.write_text(
        content,
        encoding="utf-8"
    )

    temporary_path.replace(path)


class BenchmarkRunner:

    def __init__(
        self,
        client,
        model: str,
        output_directory: Path,
        base_limits: DevelopmentLimits | None = None
    ):

        self.client = client

        self.model = model

        self.output_directory = Path(
            output_directory
        ).resolve()

        self.base_limits = (
            base_limits or DevelopmentLimits()
        )

        self.output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    def run_trial(
        self,
        spec: TrialSpec,
        task: BenchmarkTask
    ) -> TrialResult:

        if spec.task_id != task.task_id:

            raise ValueError(
                "Trial and benchmark task do not match."
            )

        expected_trial_id = (
            f"{task.task_id}"
            f"__{spec.condition.name}"
            f"__r{spec.repetition:03d}"
        )

        if spec.trial_id != expected_trial_id:

            raise ValueError(
                "Invalid trial ID."
            )

        trial_directory = (
            self.output_directory
            / spec.trial_id
        )

        trial_directory.mkdir(
            exist_ok=False,
            mode=0o700
        )

        workspace = WorkspaceManager(
            trial_directory / "source"
        )

        started = monotonic()

        limits = replace(
            self.base_limits,
            max_attempts=(
                spec.condition.max_attempts
            )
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

        evaluator = AcceptanceEvaluator(
            executor
        )

        result = TrialResult(
            spec=spec,
            difficulty=task.difficulty,
            model=self.model,
            status="not_evaluated",
            workspace_path=str(workspace.root)
        )

        try:

            developer = create_backend_developer(
                client=self.client,
                model=self.model,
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

            development = controller.run(
                objective=task.objective,
                suite=task.development_suite,
                allow_writes=True
            )

            result.development = development

            if development.status == "infrastructure_error":

                result.status = "infrastructure_error"

                result.error = development.reason

                return result

            if development.status == "agent_error":

                result.status = "not_evaluated"

                result.error = development.reason

                return result

            if development.final_workspace_digest is None:

                result.status = "infrastructure_error"

                result.error = (
                    "Final workspace could not be verified."
                )

                return result

            self.evaluate_final_workspace(
                result=result,
                task=task,
                workspace=workspace,
                executor=executor,
                evaluator=evaluator
            )

            return result

        except (
            InfrastructureFailure,
            ExecutionError,
            OSError,
            ValueError
        ) as error:

            result.status = "infrastructure_error"

            result.error = type(error).__name__

            return result

        finally:

            result.duration_seconds = (
                monotonic() - started
            )

            write_json_report(
                trial_directory / "trial_result.json",
                result.model_dump_json(indent=2)
            )

    def evaluate_final_workspace(
        self,
        result: TrialResult,
        task: BenchmarkTask,
        workspace: WorkspaceManager,
        executor: DockerExecutor,
        evaluator: AcceptanceEvaluator
    ) -> None:

        expected_digest = (
            result.development.final_workspace_digest
        )

        before_digest = workspace_digest(
            workspace
        )

        if before_digest != expected_digest:

            raise InfrastructureFailure(
                "Workspace changed after development."
            )

        evaluation_tracker = UsageTracker()

        evaluation_budget = TaskBudget(
            limits=DevelopmentLimits(
                max_attempts=1,
                max_api_requests=1,
                max_estimated_cost_usd=0.01,
                max_executions=len(
                    task.held_out_suite.cases
                ),
                max_duration_seconds=180.0,
                max_unchanged_attempts=1
            ),
            tracker=evaluation_tracker
        )

        original_budget = executor.budget

        executor.budget = evaluation_budget

        try:

            evaluation = evaluator.evaluate(
                task.held_out_suite.model_copy(
                    deep=True
                )
            )

            result.held_out = evaluation

            validate_held_out_evaluation(
                evaluation,
                task.held_out_suite
            )

            after_digest = workspace_digest(
                workspace
            )

            if after_digest != before_digest:

                raise InfrastructureFailure(
                    "Workspace changed during "
                    "held-out evaluation."
                )

            result.status = (
                "passed"
                if evaluation.succeeded
                else "failed"
            )

        except BudgetExceeded as error:

            result.status = "not_evaluated"

            result.error = (
                "Held-out evaluation budget exhausted: "
                f"{error.resource}"
            )

        finally:

            result.evaluation_executions = (
                evaluation_budget.executions
            )

            result.evaluation_seconds = (
                evaluation_budget.elapsed_seconds
            )

            executor.budget = original_budget