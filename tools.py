
import json

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError
)

from ticket_manager import TicketManager
from conversation_state import ConversationState


class ToolArguments(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class CreateTicketArguments(ToolArguments):

    requirement_id: str
    title: str
    description: str
    priority: Literal["low", "medium", "high"]
    acceptance_criteria: list[str]


class GetTicketArguments(ToolArguments):

    ticket_id: str


class ListTicketsArguments(ToolArguments):

    pass


class AssignTicketArguments(ToolArguments):

    ticket_id: str

    agent_name: Literal[
        "architect",
        "backend_developer",
        "frontend_developer",
        "qa_tester",
        "code_reviewer"
    ]


class UpdateTicketStatusArguments(ToolArguments):

    ticket_id: str

    status: Literal[
        "open",
        "in_progress",
        "completed"
    ]


class ToolRegistry:

    def __init__(
        self,
        ticket_manager: TicketManager,
        state: ConversationState
    ):

        self.ticket_manager = ticket_manager
        self.state = state

        self._tools = {

            "create_ticket": {
                "description": (
                    "Create a development ticket linked "
                    "to an existing functional requirement."
                ),
                "schema": CreateTicketArguments,
                "function": self._create_ticket,
                "requires_write": True
            },

            "get_ticket": {
                "description": (
                    "Retrieve an existing ticket by its ID."
                ),
                "schema": GetTicketArguments,
                "function": ticket_manager.get_ticket,
                "requires_write": False
            },

            "list_tickets": {
                "description": (
                    "List all existing development tickets."
                ),
                "schema": ListTicketsArguments,
                "function": ticket_manager.list_tickets,
                "requires_write": False
            },

            "assign_ticket": {
                "description": (
                    "Assign an existing ticket to a "
                    "software engineering agent."
                ),
                "schema": AssignTicketArguments,
                "function": ticket_manager.assign_ticket,
                "requires_write": True
            },

            "update_ticket_status": {
                "description": (
                    "Update the status of an existing ticket."
                ),
                "schema": UpdateTicketStatusArguments,
                "function": ticket_manager.update_ticket_status,
                "requires_write": True
            }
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

    def _create_ticket(self, **arguments):

        current = self.state.current_requirements

        if current is None:
            raise ValueError(
                "Generate product requirements first."
            )

        valid_ids = {
            requirement.id
            for requirement in current.functional_requirements
        }

        if arguments["requirement_id"] not in valid_ids:

            raise ValueError(
                "Ticket references an unknown requirement."
            )

        return self.ticket_manager.create_ticket(
            **arguments
        )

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

        # Exercise 4: Dynamic authorization.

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
