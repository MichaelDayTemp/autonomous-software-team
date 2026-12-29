
from collections.abc import Callable, Iterable
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError
)


class ToolArguments(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class ToolRegistry:

    def __init__(self):
        self._tools = {}

    def register(
        self,
        name: str,
        description: str,
        schema: type[ToolArguments],
        function: Callable[..., Any],
        requires_write: bool = True
    ) -> None:

        if not name.strip():
            raise ValueError("Tool name cannot be empty.")

        if name in self._tools:
            raise ValueError(
                f"Tool already registered: {name}"
            )

        self._tools[name] = {
            "description": description,
            "schema": schema,
            "function": function,
            "requires_write": requires_write
        }

    def definitions(self) -> list[dict]:

        return [
            {
                "type": "function",
                "name": name,
                "description": tool["description"],
                "parameters": tool["schema"].model_json_schema(),
                "strict": True
            }
            for name, tool in self._tools.items()
        ]

    def restricted_to(
        self,
        allowed_tools: Iterable[str]
    ) -> "ToolRegistry":

        allowed_tools = tuple(allowed_tools)

        unknown_tools = set(allowed_tools) - self._tools.keys()

        if unknown_tools:
            raise ValueError(
                f"Unknown tools: {sorted(unknown_tools)}"
            )

        restricted_registry = ToolRegistry()

        for name in dict.fromkeys(allowed_tools):

            restricted_registry._tools[name] = (
                self._tools[name].copy()
            )

        return restricted_registry

    def execute(
        self,
        name: str,
        arguments: str,
        allow_writes: bool = False
    ) -> dict:

        if name not in self._tools:
            return {
                "success": False,
                "error": f"Unknown tool: {name}"
            }

        tool = self._tools[name]

        if tool["requires_write"] and not allow_writes:
            return {
                "success": False,
                "error": "Write operations are not authorized."
            }

        try:
            validated = tool["schema"].model_validate_json(
                arguments
            )

            result = tool["function"](
                **validated.model_dump()
            )

            if isinstance(result, BaseModel):
                result = result.model_dump(mode="json")

            elif isinstance(result, list):
                result = [
                    item.model_dump(mode="json")
                    if isinstance(item, BaseModel)
                    else item
                    for item in result
                ]

            return {
                "success": True,
                "result": result
            }

        except (ValidationError, ValueError) as error:

            return {
                "success": False,
                "error": str(error)
            }
