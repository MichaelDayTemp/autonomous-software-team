
import unittest

from tools.tool_registry import (
    ToolRegistry,
    ToolArguments
)


class AddArguments(ToolArguments):
    a: int
    b: int


def add(a: int, b: int) -> int:
    return a + b


class TestGenericToolRegistry(unittest.TestCase):

    def setUp(self):

        self.registry = ToolRegistry()

        self.registry.register(
            name="add",
            description="Add two integers.",
            schema=AddArguments,
            function=add,
            requires_write=False
        )

    def test_register_and_execute(self):

        result = self.registry.execute(
            "add",
            '{"a": 3, "b": 4}'
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["result"], 7)

    def test_duplicate_registration(self):

        with self.assertRaises(ValueError):

            self.registry.register(
                name="add",
                description="Duplicate tool.",
                schema=AddArguments,
                function=add,
                requires_write=False
            )

    def test_default_write_denied(self):

        self.registry.register(
            name="restricted_add",
            description="Test default authorization.",
            schema=AddArguments,
            function=add
        )

        result = self.registry.execute(
            "restricted_add",
            '{"a": 1, "b": 2}'
        )

        self.assertFalse(result["success"])

    def test_scope_hides_and_blocks_tools(self):

        self.registry.register(
            name="hidden_add",
            description="Tool excluded from scope.",
            schema=AddArguments,
            function=add,
            requires_write=False
        )

        restricted = self.registry.restricted_to(
            ["add"]
        )

        names = {
            tool["name"]
            for tool in restricted.definitions()
        }

        self.assertEqual(names, {"add"})

        result = restricted.execute(
            "hidden_add",
            '{"a": 1, "b": 2}',
            allow_writes=True
        )

        self.assertFalse(result["success"])

        # The original registry remains unchanged.
        original_result = self.registry.execute(
            "hidden_add",
            '{"a": 1, "b": 2}'
        )

        self.assertTrue(original_result["success"])

    def test_unknown_scope_rejected(self):

        with self.assertRaises(ValueError):

            self.registry.restricted_to(
                ["nonexistent_tool"]
            )

    def test_empty_scope(self):

        restricted = self.registry.restricted_to([])

        self.assertEqual(
            restricted.definitions(),
            []
        )

        result = restricted.execute(
            "add",
            '{"a": 1, "b": 2}'
        )

        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
