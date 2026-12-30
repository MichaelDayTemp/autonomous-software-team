from typing import Literal

from core.ticket_manager import TicketManager
from core.conversation_state import ConversationState

from tools.tool_registry import (
    ToolArguments,
    ToolRegistry as BaseToolRegistry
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



class TicketToolRegistry(BaseToolRegistry):

    def __init__(
        self,
        ticket_manager: TicketManager,
        state: ConversationState
    ):

        super().__init__()

        self.ticket_manager = ticket_manager
        self.state = state

        self.register(
            name="create_ticket",
            description=(
                "Create a development ticket linked "
                "to an existing functional requirement."
            ),
            schema=CreateTicketArguments,
            function=self._create_ticket,
            requires_write=True
        )

        self.register(
            name="get_ticket",
            description="Retrieve an existing ticket by its ID.",
            schema=GetTicketArguments,
            function=ticket_manager.get_ticket,
            requires_write=False
        )

        self.register(
            name="list_tickets",
            description="List all existing development tickets.",
            schema=ListTicketsArguments,
            function=ticket_manager.list_tickets,
            requires_write=False
        )

        self.register(
            name="assign_ticket",
            description=(
                "Assign an existing ticket to a "
                "software engineering agent."
            ),
            schema=AssignTicketArguments,
            function=ticket_manager.assign_ticket,
            requires_write=True
        )

        self.register(
            name="update_ticket_status",
            description="Update the status of an existing ticket.",
            schema=UpdateTicketStatusArguments,
            function=ticket_manager.update_ticket_status,
            requires_write=True
        )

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


# Backward compatibility with Step 1.
ToolRegistry = TicketToolRegistry
