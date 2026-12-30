
import json

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError
)

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionResult
)


class UnitTestSummary(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    tests_run: int = Field(ge=0)
    passed: int = Field(ge=0)

    failures: int = Field(ge=0)
    errors: int = Field(ge=0)

    skipped: int = Field(ge=0)
    expected_failures: int = Field(ge=0)
    unexpected_successes: int = Field(ge=0)

    discovery_errors: list[str]
    diagnostics: list[str]

    @property
    def all_passed(self) -> bool:

        return (
            self.tests_run > 0
            and self.passed == self.tests_run
            and self.failures == 0
            and self.errors == 0
            and self.skipped == 0
            and self.expected_failures == 0
            and self.unexpected_successes == 0
            and not self.discovery_errors
        )


class TestExecutionResult(BaseModel):

    status: Literal[
        "passed",
        "failed",
        "no_tests",
        "discovery_error",
        "execution_error",
        "invalid_report"
    ]

    summary: UnitTestSummary | None = None

    execution: ExecutionResult

    error: str | None = None

    @property
    def succeeded(self) -> bool:

        return self.status == "passed"



REPORT_PREFIX = "FRAMEWORK_TEST_REPORT:"


UNITTEST_HARNESS = '''
import json
import os
import sys
import unittest


class ReportingResult(unittest.TextTestResult):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.passed = 0

    def addSuccess(self, test):

        super().addSuccess(test)

        self.passed += 1


loader = unittest.TestLoader()

if os.path.isdir("/workspace/tests"):

    suite = loader.discover(
        start_dir="/workspace/tests",
        pattern="test*.py"
    )

else:

    suite = unittest.TestSuite()


runner = unittest.TextTestRunner(
    stream=sys.stderr,
    verbosity=1,
    resultclass=ReportingResult
)

result = runner.run(suite)

diagnostics = []

for test, traceback_text in result.failures:

    diagnostics.append(
        "FAIL: " + str(test)[:200] + "\\n"
        + traceback_text[:600]
    )

for test, traceback_text in result.errors:

    diagnostics.append(
        "ERROR: " + str(test)[:200] + "\\n"
        + traceback_text[:600]
    )


report = {
    "tests_run": result.testsRun,
    "passed": result.passed,

    "failures": len(result.failures),
    "errors": len(result.errors),

    "skipped": len(result.skipped),
    "expected_failures": len(result.expectedFailures),
    "unexpected_successes": len(result.unexpectedSuccesses),

    "discovery_errors": [
        error[:800]
        for error in loader.errors[:5]
    ],

    "diagnostics": diagnostics[:10]
}

print(
    "FRAMEWORK_TEST_REPORT:"
    + json.dumps(report)
)

strict_success = (
    result.testsRun > 0
    and result.passed == result.testsRun
    and result.wasSuccessful()
    and not result.skipped
    and not result.expectedFailures
    and not result.unexpectedSuccesses
    and not loader.errors
)

sys.exit(0 if strict_success else 1)
'''



class TestExecutor:

    def __init__(
        self,
        executor: DockerExecutor
    ):

        self.executor = executor

    def run_tests(self) -> TestExecutionResult:

        execution = self.executor.run_harness(
            UNITTEST_HARNESS
        )

        return self.interpret_execution(
            execution
        )

    @staticmethod
    def interpret_execution(
        execution: ExecutionResult
    ) -> TestExecutionResult:

        if (
            execution.status != "completed"
            or execution.output_truncated
        ):

            return TestExecutionResult(
                status="execution_error",
                execution=execution,
                error=(
                    "Test process did not complete: "
                    f"{execution.status}"
                )
            )

        reports = [
            line[len(REPORT_PREFIX):]
            for line in execution.stdout.splitlines()
            if line.startswith(REPORT_PREFIX)
        ]

        if len(reports) != 1:

            return TestExecutionResult(
                status="invalid_report",
                execution=execution,
                error=(
                    "Expected exactly one structured "
                    "test report."
                )
            )

        try:

            summary = UnitTestSummary.model_validate_json(
                reports[0]
            )

            # Not every unittest error necessarily
            # corresponds to a started test method.
            # Avoid imposing an incorrect sum invariant.
            if summary.passed > summary.tests_run:

                raise ValueError(
                    "Passing count exceeds test count."
                )

        except (ValidationError, ValueError):

            return TestExecutionResult(
                status="invalid_report",
                execution=execution,
                error="Malformed test report."
            )

        expected_exit = (
            0 if summary.all_passed else 1
        )

        if execution.exit_code != expected_exit:

            return TestExecutionResult(
                status="invalid_report",
                summary=summary,
                execution=execution,
                error=(
                    "Test report and process exit "
                    "code disagree."
                )
            )

        if summary.discovery_errors:

            status = "discovery_error"

        elif summary.all_passed:

            status = "passed"

        elif (
            summary.tests_run == 0
            and summary.errors == 0
            and summary.failures == 0
            and summary.skipped == 0
            and summary.expected_failures == 0
            and summary.unexpected_successes == 0
        ):

            status = "no_tests"

        else:

            status = "failed"

        return TestExecutionResult(
            status=status,
            summary=summary,
            execution=execution
        )
