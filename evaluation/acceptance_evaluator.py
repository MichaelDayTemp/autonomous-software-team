
import json
import re

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
    model_validator
)

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult
)


class AcceptanceCase(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True
    )

    id: str = Field(min_length=1, max_length=80)

    args: list[JsonValue]

    expected: JsonValue


class AcceptanceSuite(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True
    )

    task_id: str

    module: str
    function: str

    cases: list[AcceptanceCase] = Field(
        min_length=1,
        max_length=20
    )

    @field_validator("module")
    @classmethod
    def validate_module(cls, value):

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            value
        ):
            raise ValueError(
                "Module must be a simple Python identifier."
            )

        return value

    @field_validator("function")
    @classmethod
    def validate_function(cls, value):

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            value
        ):
            raise ValueError(
                "Function must be a simple Python identifier."
            )

        return value

    @model_validator(mode="after")
    def validate_cases(self):

        ids = [
            case.id
            for case in self.cases
        ]

        if len(ids) != len(set(ids)):
            raise ValueError(
                "Acceptance case IDs must be unique."
            )

        return self


class AcceptanceCaseResult(BaseModel):

    case_id: str

    status: Literal[
        "passed",
        "failed",
        "execution_error",
        "invalid_output"
    ]

    actual: JsonValue = None

    error: str | None = None

    execution: ExecutionResult


class AcceptanceEvaluation(BaseModel):

    task_id: str

    status: Literal[
        "passed",
        "failed",
        "incomplete"
    ]

    total_cases: int

    passed_cases: int

    results: list[AcceptanceCaseResult]

    @property
    def succeeded(self) -> bool:

        return (
            self.status == "passed"
            and self.total_cases > 0
            and self.passed_cases == self.total_cases
            and len(self.results) == self.total_cases
        )



ACCEPTANCE_PREFIX = "FRAMEWORK_ACCEPTANCE_RESULT:"


def build_acceptance_harness(
    module: str,
    function: str,
    args: list[JsonValue]
) -> str:

    # Encode arguments as data, rather than
    # interpolating them directly as Python code.
    arguments_json = json.dumps(
        args,
        allow_nan=False
    )

    return f'''
import importlib
import json

arguments = json.loads({arguments_json!r})

module = importlib.import_module({module!r})

function = getattr(module, {function!r})

result = function(*arguments)

print(
    {ACCEPTANCE_PREFIX!r}
    + json.dumps(result, allow_nan=False)
)
'''



class AcceptanceEvaluator:

    def __init__(
        self,
        executor: DockerExecutor
    ):

        self.executor = executor

    def evaluate(
        self,
        suite: AcceptanceSuite
    ) -> AcceptanceEvaluation:

        # Freeze one version of the generated application
        # for the entire acceptance evaluation.
        snapshot = self.executor.capture_snapshot()

        results = []

        for case in suite.cases:

            harness = build_acceptance_harness(
                suite.module,
                suite.function,
                case.args
            )

            execution = self.executor.run_harness(
                harness,
                snapshot=snapshot
            )

            result = self._evaluate_case(
                case,
                execution
            )

            results.append(result)

            # Infrastructure failures should not trigger
            # more container executions automatically.
            if execution.status == "infrastructure_error":
                break

        passed = sum(
            result.status == "passed"
            for result in results
        )

        if len(results) != len(suite.cases):

            status = "incomplete"

        elif any(
            result.execution.status == "infrastructure_error"
            for result in results
        ):

            status = "incomplete"

        elif passed == len(suite.cases):

            status = "passed"

        else:

            status = "failed"

        return AcceptanceEvaluation(
            task_id=suite.task_id,
            status=status,
            total_cases=len(suite.cases),
            passed_cases=passed,
            results=results
        )

    @staticmethod
    def _evaluate_case(
        case: AcceptanceCase,
        execution: ExecutionResult
    ) -> AcceptanceCaseResult:

        if (
            not execution.succeeded
            or execution.output_truncated
        ):

            return AcceptanceCaseResult(
                case_id=case.id,
                status="execution_error",
                execution=execution,
                error="Program execution failed."
            )

        reports = [
            line[len(ACCEPTANCE_PREFIX):]
            for line in execution.stdout.splitlines()
            if line.startswith(ACCEPTANCE_PREFIX)
        ]

        if len(reports) != 1:

            return AcceptanceCaseResult(
                case_id=case.id,
                status="invalid_output",
                execution=execution,
                error="Expected exactly one result."
            )

        try:

            actual = json.loads(reports[0])

            actual_json = json.dumps(
                actual,
                sort_keys=True,
                allow_nan=False
            )

            expected_json = json.dumps(
                case.expected,
                sort_keys=True,
                allow_nan=False
            )

        except (ValueError, TypeError, RecursionError):

            return AcceptanceCaseResult(
                case_id=case.id,
                status="invalid_output",
                execution=execution,
                error="Invalid JSON result."
            )

        passed = actual_json == expected_json

        return AcceptanceCaseResult(
            case_id=case.id,
            status="passed" if passed else "failed",
            actual=actual,
            execution=execution,
            error=None if passed else "Incorrect result."
        )
