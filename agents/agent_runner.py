
import json

from core.usage_tracker import UsageTracker
from tools.tool_registry import ToolRegistry


class AgentRunner:

    def __init__(
        self,
        client,
        model: str,
        tracker: UsageTracker,
        registry: ToolRegistry
    ):

        self.client = client
        self.model = model
        self.tracker = tracker
        self.registry = registry

    def run(
        self,
        objective: str,
        instructions: str,
        agent_name: str,
        max_steps: int = 12,
        allow_writes: bool = False
    ) -> str:

        if max_steps < 1:
            raise ValueError(
                "max_steps must be positive."
            )

        previous_response_id = None

        next_input = objective

        for step in range(max_steps):

            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=next_input,
                previous_response_id=previous_response_id,
                tools=self.registry.definitions(),
                tool_choice="auto",
                parallel_tool_calls=False,
                max_output_tokens=2000,
                store=True
            )

            if response.usage is not None:

                self.tracker.record(
                    self.model,
                    response.usage.input_tokens,
                    response.usage.output_tokens,
                    agent_name=agent_name
                )

            if response.status != "completed":

                raise RuntimeError(
                    f"Agent response incomplete: "
                    f"{response.status}"
                )

            calls = [
                item
                for item in response.output
                if item.type == "function_call"
            ]

            if not calls:

                if not response.output_text.strip():
                    raise RuntimeError(
                        "Agent returned no final response."
                    )

                return response.output_text

            # Reserve an iteration for processing tool results.
            if step == max_steps - 1:
                raise RuntimeError(
                    "Agent reached its execution limit."
                )

            tool_outputs = []

            for call in calls:

                print(f"[Tool call] {call.name}")

                result = self.registry.execute(
                    name=call.name,
                    arguments=call.arguments,
                    allow_writes=allow_writes
                )

                print(
                    f"[Tool result] "
                    f"success={result['success']}"
                )

                tool_outputs.append({
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result)
                })

            previous_response_id = response.id

            next_input = tool_outputs

        raise RuntimeError(
            "Agent execution limit reached."
        )
