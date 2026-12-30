
import json
import unittest

from core.schemas import (
    ProductRequirements,
    FunctionalRequirement
)

from core.conversation_state import ConversationState
from core.ticket_manager import TicketManager
from tools.ticket_tools import ToolRegistry


class TestToolRegistry(unittest.TestCase):

    def setUp(self):

        self.state = ConversationState()

        self.manager = TicketManager()

        self.registry = ToolRegistry(
            self.manager,
            self.state
        )

        product = ProductRequirements(
            application_name="Homework Tracker",
            product_overview="Track assignments.",
            functional_requirements=[
                FunctionalRequirement(
                    id="FR-001",
                    title="Create assignments",
                    description="Create homework assignments.",
                    priority="high",
                    acceptance_criteria=[
                        "Assignments appear in the list."
                    ]
                )
            ],
            non_functional_requirements=[],
            constraints=[],
            acceptance_criteria=[
                "Students can manage assignments."
            ],
            assumptions=[]
        )

        self.state.commit(
            "Create homework tracker.",
            product
        )

        self.arguments = {
            "requirement_id": "FR-001",
            "title": "Implement assignment creation",
            "description": "Create assignment functionality.",
            "priority": "high",
            "acceptance_criteria": [
                "Assignments can be created."
            ]
        }

    def test_tool_definitions(self):

        names = {
            tool["name"]
            for tool in self.registry.definitions()
        }

        self.assertIn("create_ticket", names)
        self.assertIn("get_ticket", names)
        self.assertIn("list_tickets", names)
        self.assertIn("assign_ticket", names)

    def test_create_ticket(self):

        result = self.registry.execute(
            "create_ticket",
            json.dumps(self.arguments),
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"]["id"],
            "TICKET-001"
        )

    def test_unknown_tool(self):

        result = self.registry.execute(
            "unknown_tool",
            "{}"
        )

        self.assertFalse(result["success"])

    def test_invalid_json(self):

        result = self.registry.execute(
            "create_ticket",
            "invalid JSON",
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            len(self.manager.list_tickets()), 0
        )

    def test_invalid_arguments(self):

        self.arguments["priority"] = "urgent"

        result = self.registry.execute(
            "create_ticket",
            json.dumps(self.arguments),
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            len(self.manager.list_tickets()), 0
        )

    def test_unknown_requirement(self):

        self.arguments["requirement_id"] = "FR-999"

        result = self.registry.execute(
            "create_ticket",
            json.dumps(self.arguments),
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            len(self.manager.list_tickets()), 0
        )

    def test_unauthorized_write(self):

        result = self.registry.execute(
            "create_ticket",
            json.dumps(self.arguments),
            allow_writes=False
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            len(self.manager.list_tickets()), 0
        )

    def test_read_without_write_permission(self):

        result = self.registry.execute(
            "list_tickets",
            "{}",
            allow_writes=False
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["result"], [])


if __name__ == "__main__":
    unittest.main()
