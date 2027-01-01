
import json

from core.usage_tracker import UsageTracker
from tools.tool_registry import ToolRegistry
from orchestration.budget import TaskBudget
from pydantic import BaseModel


from core.api_retry import (
    APIRetryPolicy,
    request_with_retry
)

class AgentStepLimitExceeded(RuntimeError):
    """The agent exhausted its allocated model iterations."""

class IncompleteAgentResponse(RuntimeError):
    """The model returned an incomplete response."""


class EmptyAgentResponse(RuntimeError):
    """The model returned no usable final response."""

class AgentRunner:

    def __init__(
        self,
        client,
        model: str,
        tracker: UsageTracker,
        registry: ToolRegistry,
        budget: TaskBudget | None = None
    ):

        self.client = client
        self.model = model
        self.tracker = tracker
        self.registry = registry
        self.budget = budget
        self.tool_history: list[dict] = []

        self.api_retry_policy: APIRetryPolicy | None = None

        self.api_retry_history = []
        

    def run(
        self,
        objective: str,
        instructions: str,
        agent_name: str,
        max_steps: int = 12,
        allow_writes: bool = False,
        response_schema: type[BaseModel] | None = None
    ) -> str:

        self.tool_history.clear()
        self.api_retry_history.clear()

        if max_steps < 1:
            raise ValueError(
                "max_steps must be positive."
            )

        previous_response_id = None

        next_input = objective

        request_options = {}

        if response_schema is not None:

            request_options["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": response_schema.__name__,
                    "schema": response_schema.model_json_schema(),
                    "strict": True
                }
            }

        for step in range(max_steps):

            client = self.client

            if self.api_retry_policy is not None:

                client = self.client.with_options(
                    max_retries=0
                )

            response = request_with_retry(
                lambda: client.responses.create(
                    model=self.model,
                    instructions=instructions,
                    input=next_input,
                    previous_response_id=previous_response_id,
                    tools=self.registry.definitions(),
                    tool_choice="auto",
                    parallel_tool_calls=False,
                    max_output_tokens=2000,
                    store=True,
                    **request_options
                ),
                budget=self.budget,
                policy=self.api_retry_policy,
                history=self.api_retry_history
            )

            if response.usage is not None:

                self.tracker.record(
                    self.model,
                    response.usage.input_tokens,
                    response.usage.output_tokens,
                    agent_name=agent_name
                )

            if self.budget is not None:

                if response.usage is None:

                    raise RuntimeError(
                        "Cannot account for API usage."
                    )

                self.budget.check()

            if response.status != "completed":

                details = getattr(
                    response,
                    "incomplete_details",
                    None
                )

                reason = getattr(
                    details,
                    "reason",
                    None
                )

                if (
                    response.status == "incomplete"
                    and reason in (
                        None,
                        "max_output_tokens"
                    )
                ):

                    raise IncompleteAgentResponse(
                        "Agent response was incomplete."
                    )

                raise RuntimeError(
                    f"Agent response failed: "
                    f"{response.status}"
                )

            if response_schema is not None:

                refused = any(
                    content.type == "refusal"
                    for item in response.output
                    if item.type == "message"
                    for content in item.content
                )

                if refused:
                    raise RuntimeError(
                        "Agent refused to generate the structured response."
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
                raise AgentStepLimitExceeded(
                    "Agent reached its execution limit."
                )

            tool_outputs = []

            for call in calls:

                if self.budget is not None:

                    self.budget.check()

                print(f"[Tool call] {call.name}")

                result = self.registry.execute(
                    name=call.name,
                    arguments=call.arguments,
                    allow_writes=allow_writes
                )

                event = {
                    "name": call.name,
                    "call_id": call.call_id,
                    "success": result["success"]
                }

                if result["success"]:

                    payload = result.get("result")

                    if isinstance(payload, dict):

                        path = payload.get("path")

                        if isinstance(path, str):

                            event["path"] = path

                        size_bytes = payload.get("size_bytes")

                        if type(size_bytes) is int:

                            event["size_bytes"] = size_bytes

                self.tool_history.append(event)

                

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

        raise AgentStepLimitExceeded(
            "Agent execution limit reached."
        )
