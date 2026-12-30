
from tools.tool_registry import (
    ToolRegistry,
    ToolArguments
)

from sandbox.docker_executor import DockerExecutor


class RunPythonArguments(ToolArguments):

    path: str


EXECUTION_TOOL_NAMES = (
    "run_python",
)


def register_execution_tools(
    registry: ToolRegistry,
    executor: DockerExecutor
) -> None:

    registry.register(
        name="run_python",

        description=(
            "Execute an existing Python script "
            "inside an isolated Docker container. "
            "Provide a relative workspace path. "
            "Returns execution status, exit code, "
            "standard output, standard error, "
            "and execution duration."
        ),

        schema=RunPythonArguments,

        function=executor.run_python,

        requires_write=True
    )


class ExecutionToolRegistry(ToolRegistry):

    def __init__(
        self,
        executor: DockerExecutor
    ):

        super().__init__()

        register_execution_tools(
            self,
            executor
        )
