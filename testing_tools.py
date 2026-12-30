
from tools.tool_registry import (
    ToolRegistry,
    ToolArguments
)

from evaluation.test_executor import TestExecutor


class RunTestsArguments(ToolArguments):

    pass


TESTING_TOOL_NAMES = (
    "run_tests",
)


def register_testing_tools(
    registry: ToolRegistry,
    test_executor: TestExecutor
) -> None:

    registry.register(
        name="run_tests",

        description=(
            "Discover and execute Python unittest tests "
            "inside the assigned workspace's tests/ "
            "directory using an isolated Docker container. "
            "Returns structured test counts, diagnostic "
            "messages, execution status, and duration."
        ),

        schema=RunTestsArguments,

        function=test_executor.run_tests,

        requires_write=True
    )


class TestingToolRegistry(ToolRegistry):

    def __init__(
        self,
        test_executor: TestExecutor
    ):

        super().__init__()

        register_testing_tools(
            self,
            test_executor
        )
