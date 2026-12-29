
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:

    name: str
    instructions: str
    allowed_tools: tuple[str, ...]

    max_steps: int = 12
    can_write: bool = False

    def __post_init__(self):

        if not self.name.strip():
            raise ValueError(
                "Agent name cannot be empty."
            )

        if not self.instructions.strip():
            raise ValueError(
                "Agent instructions cannot be empty."
            )

        if self.max_steps < 1:
            raise ValueError(
                "max_steps must be positive."
            )

        if len(set(self.allowed_tools)) != len(self.allowed_tools):
            raise ValueError(
                "Duplicate tools in agent configuration."
            )
