
import json
import unittest

from tempfile import TemporaryDirectory

from tools.filesystem_tools import FilesystemToolRegistry
from sandbox.workspace_manager import WorkspaceManager


class TestFilesystemTools(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.workspace = WorkspaceManager(
            self.directory.name
        )

        self.registry = FilesystemToolRegistry(
            self.workspace
        )

    def test_tool_definitions(self):

        definitions = {
            tool["name"]: tool
            for tool in self.registry.definitions()
        }

        expected = {
            "list_files",
            "read_file",
            "write_file"
        }

        self.assertTrue(
            expected.issubset(definitions)
        )

        write_schema = definitions[
            "write_file"
        ]["parameters"]

        self.assertEqual(
            set(write_schema["required"]),
            {"path", "content"}
        )

        self.assertFalse(
            write_schema["additionalProperties"]
        )

    def test_authorized_write(self):

        result = self.registry.execute(
            name="write_file",
            arguments=json.dumps({
                "path": "app.py",
                "content": "example"
            }),
            allow_writes=True
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            self.workspace.read_file(
                "app.py"
            )["content"],
            "example"
        )

    def test_unauthorized_write(self):

        result = self.registry.execute(
            name="write_file",
            arguments=json.dumps({
                "path": "app.py",
                "content": "example"
            }),
            allow_writes=False
        )

        self.assertFalse(result["success"])

        self.assertFalse(
            (self.workspace.root / "app.py").exists()
        )

    def test_read_without_write_approval(self):

        self.workspace.write_file(
            "app.py",
            "example"
        )

        result = self.registry.execute(
            name="read_file",
            arguments='{"path": "app.py"}'
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"]["content"],
            "example"
        )

    def test_list_without_write_approval(self):

        self.workspace.write_file(
            "app.py",
            "example"
        )

        result = self.registry.execute(
            name="list_files",
            arguments='{"path": "."}'
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["result"][0]["path"],
            "app.py"
        )

    def test_invalid_tool_arguments(self):

        invalid_arguments = [
            '{"path": 123}',
            '{"path": "app.py", "extra": true}',
            '{}',
            'invalid json'
        ]

        for arguments in invalid_arguments:

            with self.subTest(arguments=arguments):

                result = self.registry.execute(
                    name="read_file",
                    arguments=arguments
                )

                self.assertFalse(result["success"])

    def test_security_error_is_structured(self):

        result = self.registry.execute(
            name="write_file",
            arguments=json.dumps({
                "path": "../outside.txt",
                "content": "example"
            }),
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.assertIn(
            "Invalid path",
            result["error"]
        )

    def test_readonly_registry_scope(self):

        restricted = self.registry.restricted_to(
            ["list_files", "read_file"]
        )

        result = restricted.execute(
            name="write_file",
            arguments=json.dumps({
                "path": "app.py",
                "content": "example"
            }),
            allow_writes=True
        )

        self.assertFalse(result["success"])

        self.assertFalse(
            (self.workspace.root / "app.py").exists()
        )

    def test_independent_workspaces(self):

        with TemporaryDirectory() as directory:

            other_workspace = WorkspaceManager(
                directory
            )

            other_registry = FilesystemToolRegistry(
                other_workspace
            )

            self.workspace.write_file(
                "app.py",
                "First workspace"
            )

            other_workspace.write_file(
                "app.py",
                "Second workspace"
            )

            result = other_registry.execute(
                name="read_file",
                arguments='{"path": "app.py"}'
            )

            self.assertTrue(result["success"])

            self.assertEqual(
                result["result"]["content"],
                "Second workspace"
            )

            self.assertEqual(
                self.workspace.read_file(
                    "app.py"
                )["content"],
                "First workspace"
            )


if __name__ == "__main__":
    unittest.main()
