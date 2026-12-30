from agents.agent import Agent

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG
)

from core.usage_tracker import (
    UsageTracker,
    MODEL_PRICING
)

from sandbox.workspace_manager import WorkspaceManager
from sandbox.docker_executor import DockerExecutor

from evaluation.test_executor import TestExecutor

from tools.tool_registry import ToolRegistry

from tools.filesystem_tools import FilesystemToolRegistry

from tools.execution_tools import (
    register_execution_tools
)

from tools.testing_tools import (
    register_testing_tools
)


def build_backend_developer_registry(
    workspace: WorkspaceManager,
    executor: DockerExecutor,
    test_executor: TestExecutor
) -> ToolRegistry:

    registry = FilesystemToolRegistry(workspace)

    register_execution_tools(
        registry,
        executor
    )

    register_testing_tools(
        registry,
        test_executor
    )

    return registry


def create_backend_developer(
    client,
    model: str,
    tracker: UsageTracker,
    workspace: WorkspaceManager
) -> Agent:

    if model not in MODEL_PRICING:

        raise ValueError(
            f"Unsupported model for usage tracking: {model}"
        )

    executor = DockerExecutor(workspace)

    test_executor = TestExecutor(executor)

    registry = build_backend_developer_registry(
        workspace=workspace,
        executor=executor,
        test_executor=test_executor
    )

    return Agent(
        config=BACKEND_DEVELOPER_CONFIG,
        client=client,
        model=model,
        tracker=tracker,
        registry=registry
    )