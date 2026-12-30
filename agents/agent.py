from agents.agent_config import AgentConfig
from agents.agent_runner import AgentRunner

from tools.tool_registry import ToolRegistry
from core.usage_tracker import UsageTracker

from orchestration.budget import TaskBudget


class Agent:

    def __init__(
        self,
        config: AgentConfig,
        client,
        model: str,
        tracker: UsageTracker,
        registry: ToolRegistry,
        budget: TaskBudget | None = None
    ):

        self.config = config

        self.runner = AgentRunner(
            client=client,
            model=model,
            tracker=tracker,
            registry=registry.restricted_to(
                config.allowed_tools
            ),
            budget=budget
        )

    def run(
        self,
        objective: str,
        allow_writes: bool = False
    ) -> str:

        if not objective.strip():
            raise ValueError(
                "Agent objective cannot be empty."
            )

        effective_write_permission = (
            self.config.can_write and allow_writes
        )

        return self.runner.run(
            objective=objective,
            instructions=self.config.instructions,
            agent_name=self.config.name,
            max_steps=self.config.max_steps,
            allow_writes=effective_write_permission
        )
