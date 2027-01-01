from agents.agent import Agent

from agents.agent_profiles import (
    BACKEND_DEVELOPER_CONFIG,
    REVIEW_REVISION_DEVELOPER_CONFIG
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

from orchestration.budget import TaskBudget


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
    workspace: WorkspaceManager,
    executor: DockerExecutor | None = None,
    budget: TaskBudget | None = None,
    *,
    for_review_revision: bool = False
) -> Agent:

    if model not in MODEL_PRICING:

        raise ValueError(
            f"Unsupported model for usage tracking: {model}"
        )

    if budget is not None:

        if budget.tracker is not tracker:

            raise ValueError(
                "Agent and budget must share a usage tracker."
            )

    if executor is None:

        if budget is None:

            executor = DockerExecutor(workspace)

        else:

            executor = DockerExecutor(
                workspace,
                budget=budget
            )

    else:

        if executor.workspace is not workspace:

            raise ValueError(
                "Executor must use the developer workspace."
            )

        if executor.budget is not budget:

            raise ValueError(
                "Executor and developer must share a budget."
            )

    test_executor = TestExecutor(executor)

    registry = build_backend_developer_registry(
        workspace=workspace,
        executor=executor,
        test_executor=test_executor
    )
    
    config = (
        REVIEW_REVISION_DEVELOPER_CONFIG
        if for_review_revision
        else BACKEND_DEVELOPER_CONFIG
    )

    return Agent(
        config=config,
        client=client,
        model=model,
        tracker=tracker,
        registry=registry,
        budget=budget,
        workspace=workspace
    )