
import unittest

from pydantic import ValidationError
from core.ticket_manager import TicketManager


class TestTicketManager(unittest.TestCase):

    def setUp(self):

        self.manager = TicketManager()

        self.data = {
            "requirement_id": "FR-001",
            "title": "Create assignments",
            "description": "Implement assignment creation.",
            "priority": "high",
            "acceptance_criteria": [
                "Assignments appear in the list."
            ]
        }

    def test_initial_state(self):

        self.assertEqual(
            self.manager.list_tickets(), []
        )

    def test_create_ticket(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        self.assertEqual(ticket.id, "TICKET-001")
        self.assertEqual(ticket.status, "open")
        self.assertEqual(ticket.assigned_to, "unassigned")

    def test_sequential_ids(self):

        first = self.manager.create_ticket(
            **self.data
        )

        second_data = self.data.copy()

        second_data["title"] = "Edit assignments"

        second = self.manager.create_ticket(
            **second_data
        )

        self.assertEqual(first.id, "TICKET-001")
        self.assertEqual(second.id, "TICKET-002")

    def test_get_ticket(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        retrieved = self.manager.get_ticket(
            ticket.id
        )

        self.assertEqual(ticket, retrieved)

    def test_unknown_ticket(self):

        with self.assertRaises(ValueError):

            self.manager.get_ticket("TICKET-999")

    def test_assign_ticket(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        self.manager.assign_ticket(
            ticket.id,
            "backend_developer"
        )

        updated = self.manager.get_ticket(ticket.id)

        self.assertEqual(
            updated.assigned_to,
            "backend_developer"
        )

    def test_invalid_agent(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        with self.assertRaises(ValidationError):

            self.manager.assign_ticket(
                ticket.id,
                "unknown_agent"
            )

        self.assertEqual(
            self.manager.get_ticket(ticket.id).assigned_to,
            "unassigned"
        )

    def test_duplicate_ticket(self):

        self.manager.create_ticket(**self.data)

        duplicate = self.data.copy()

        duplicate["title"] = "CREATE ASSIGNMENTS"

        with self.assertRaises(ValueError):

            self.manager.create_ticket(**duplicate)

        self.assertEqual(
            len(self.manager.list_tickets()), 1
        )

    def test_empty_title(self):

        self.data["title"] = "   "

        with self.assertRaises(ValueError):

            self.manager.create_ticket(**self.data)

    def test_update_status(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        updated = self.manager.update_ticket_status(
            ticket.id,
            "in_progress"
        )

        self.assertEqual(
            updated.status,
            "in_progress"
        )

        self.assertEqual(
            self.manager.get_ticket(ticket.id).status,
            "in_progress"
        )

    def test_read_isolation(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        retrieved = self.manager.get_ticket(ticket.id)

        retrieved.title = "Modified title"

        self.assertEqual(
            self.manager.get_ticket(ticket.id).title,
            "Create assignments"
        )

    def test_affected_tickets(self):

        ticket = self.manager.create_ticket(
            **self.data
        )

        changes = {
            "added": [],
            "removed": ["FR-001"],
            "modified": [],
            "unchanged": []
        }

        affected = self.manager.find_affected_tickets(
            changes
        )

        self.assertEqual(len(affected), 1)
        self.assertEqual(affected[0].id, ticket.id)

    def test_reset(self):

        self.manager.create_ticket(**self.data)

        self.manager.reset()

        self.assertEqual(
            self.manager.list_tickets(), []
        )


if __name__ == "__main__":
    unittest.main()
