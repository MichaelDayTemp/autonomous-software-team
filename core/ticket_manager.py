
from core.schemas import Ticket


class TicketManager:

    def __init__(self):
        self._tickets: dict[str, Ticket] = {}
        self._next_id = 1


    def create_ticket(
        self,
        requirement_id: str,
        title: str,
        description: str,
        priority: str,
        acceptance_criteria: list[str]
    ) -> Ticket:

        if not requirement_id.strip():
            raise ValueError("Requirement ID cannot be empty.")

        if not title.strip():
            raise ValueError("Ticket title cannot be empty.")

        if not description.strip():
            raise ValueError("Description cannot be empty.")

        if not acceptance_criteria or any(
            not item.strip() for item in acceptance_criteria
        ):
            raise ValueError(
                "Acceptance criteria cannot be empty."
            )

        # Exercise 1: Check for duplicates BEFORE creating a ticket.

        for existing in self._tickets.values():

            if (
                existing.requirement_id == requirement_id
                and existing.title.strip().casefold()
                == title.strip().casefold()
            ):

                raise ValueError(
                    f"Duplicate ticket: {existing.id}"
                )

        # Generate a new ticket identifier.

        ticket_id = f"TICKET-{self._next_id:03d}"

        ticket = Ticket(
            id=ticket_id,
            requirement_id=requirement_id,
            title=title,
            description=description,
            priority=priority,
            acceptance_criteria=acceptance_criteria,
            assigned_to="unassigned",
            status="open"
        )

        self._tickets[ticket_id] = ticket.model_copy(
            deep=True
        )

        self._next_id += 1

        return ticket


    def get_ticket(self, ticket_id: str) -> Ticket:

        if ticket_id not in self._tickets:
            raise ValueError(
                f"Ticket not found: {ticket_id}"
            )

        return self._tickets[ticket_id].model_copy(
            deep=True
        )

    def list_tickets(self) -> list[Ticket]:

        return [
            ticket.model_copy(deep=True)
            for ticket in self._tickets.values()
        ]

    def assign_ticket(
        self,
        ticket_id: str,
        agent_name: str
    ) -> Ticket:

        ticket = self.get_ticket(ticket_id)

        data = ticket.model_dump()

        data["assigned_to"] = agent_name

        updated = Ticket.model_validate(data)

        self._tickets[ticket_id] = updated.model_copy(
            deep=True
        )

        return updated

    def reset(self) -> None:

        self._tickets.clear()
        self._next_id = 1

    def update_ticket_status(
        self,
        ticket_id: str,
        status: str
    ) -> Ticket:

        ticket = self.get_ticket(ticket_id)

        data = ticket.model_dump()

        data["status"] = status

        updated = Ticket.model_validate(data)

        self._tickets[ticket_id] = updated.model_copy(
            deep=True
        )

        return updated

        
    def find_affected_tickets(
        self,
        changes: dict
    ) -> list[Ticket]:

        affected_ids = (
            set(changes["removed"])
            | set(changes["modified"])
        )

        return [
            ticket.model_copy(deep=True)
            for ticket in self._tickets.values()
            if ticket.requirement_id in affected_ids
        ]
        
