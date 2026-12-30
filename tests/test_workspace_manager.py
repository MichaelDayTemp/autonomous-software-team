
import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sandbox.workspace_manager import (
    WorkspaceManager,
    WorkspaceLimits,
    WorkspaceError,
    WorkspaceSecurityError,
    WorkspaceLimitError
)


class TestWorkspaceManager(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.base = Path(self.directory.name)

        self.workspace = WorkspaceManager(
            self.base / "workspace"
        )

        self.outside_file = (
            self.base / "outside.txt"
        )

        self.outside_file.write_text(
            "Protected contents",
            encoding="utf-8"
        )

    def test_create_and_read_file(self):

        result = self.workspace.write_file(
            "hello.txt",
            "Hello world"
        )

        self.assertTrue(result["created"])
        self.assertFalse(result["modified"])

        read = self.workspace.read_file("hello.txt")

        self.assertEqual(
            read["content"],
            "Hello world"
        )

    def test_overwrite_file(self):

        self.workspace.write_file(
            "hello.txt",
            "Original"
        )

        result = self.workspace.write_file(
            "hello.txt",
            "Modified"
        )

        self.assertFalse(result["created"])
        self.assertTrue(result["modified"])

        self.assertEqual(
            self.workspace.read_file(
                "hello.txt"
            )["content"],
            "Modified"
        )

    def test_nested_directories_created(self):

        self.workspace.write_file(
            "src/utils/helper.py",
            "example"
        )

        self.assertTrue(
            (
                self.workspace.root
                / "src/utils/helper.py"
            ).is_file()
        )

    def test_list_files(self):

        self.workspace.write_file(
            "src/app.py",
            "example"
        )

        self.workspace.write_file(
            "README.md",
            "Documentation"
        )

        entries = self.workspace.list_files()

        self.assertEqual(
            [entry["path"] for entry in entries],
            [
                "README.md",
                "src",
                "src/app.py"
            ]
        )

    def test_list_subdirectory(self):

        self.workspace.write_file(
            "src/app.py",
            "example"
        )

        self.workspace.write_file(
            "README.md",
            "Documentation"
        )

        entries = self.workspace.list_files("src")

        self.assertEqual(
            [entry["path"] for entry in entries],
            ["src/app.py"]
        )

    def test_missing_file(self):

        with self.assertRaises(WorkspaceError):

            self.workspace.read_file(
                "missing.txt"
            )

    def test_parent_traversal_read(self):

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.read_file(
                "../outside.txt"
            )

    def test_parent_traversal_write(self):

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.write_file(
                "../outside.txt",
                "Unauthorized modification"
            )

        self.assertEqual(
            self.outside_file.read_text(
                encoding="utf-8"
            ),
            "Protected contents"
        )

    def test_absolute_path_rejected(self):

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.read_file(
                str(self.outside_file)
            )

    def test_invalid_paths(self):

        paths = [
            "",
            ".env",
            ".git/config",
            "src//app.py",
            "src/./app.py",
            "src/../app.py",
            "folder\\file.py",
            "C:/file.py",
            "invalid\x00name.py"
        ]

        for path in paths:

            with self.subTest(path=path):

                with self.assertRaises(
                    WorkspaceSecurityError
                ):

                    self.workspace.read_file(path)

    def test_symbolic_link_escape(self):

        link = (
            self.workspace.root
            / "linked.txt"
        )

        link.symlink_to(self.outside_file)

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.read_file("linked.txt")

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.write_file(
                "linked.txt",
                "Unauthorized modification"
            )

        self.assertEqual(
            self.outside_file.read_text(
                encoding="utf-8"
            ),
            "Protected contents"
        )

    def test_symbolic_link_directory_escape(self):

        link = (
            self.workspace.root
            / "linked_directory"
        )

        link.symlink_to(
            self.base,
            target_is_directory=True
        )

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.write_file(
                "linked_directory/outside.txt",
                "Unauthorized modification"
            )

        self.assertEqual(
            self.outside_file.read_text(
                encoding="utf-8"
            ),
            "Protected contents"
        )

    def test_hard_link_rejected(self):

        link = (
            self.workspace.root
            / "hardlink.txt"
        )

        os.link(self.outside_file, link)

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.read_file(
                "hardlink.txt"
            )

    @unittest.skipUnless(
        hasattr(os, "mkfifo"),
        "Requires POSIX named pipe support."
    )
    def test_special_file_rejected(self):

        os.mkfifo(
            self.workspace.root / "pipe"
        )

        with self.assertRaises(
            WorkspaceSecurityError
        ):

            self.workspace.read_file("pipe")

    def test_file_size_limit(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_file_bytes=10
            )
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "large.txt",
                "a" * 11
            )

        self.assertFalse(
            (workspace.root / "large.txt").exists()
        )

    def test_unicode_size_accounting(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_file_bytes=5
            )
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "unicode.txt",
                "\u4f60\u597d"
            )

    def test_workspace_size_limit(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_file_bytes=10,
                max_workspace_bytes=15
            )
        )

        workspace.write_file(
            "first.txt",
            "a" * 10
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "second.txt",
                "b" * 6
            )

        self.assertEqual(
            workspace.get_usage().total_bytes,
            10
        )

    def test_overwrite_quota_accounting(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_workspace_bytes=10
            )
        )

        workspace.write_file(
            "first.txt",
            "a" * 8
        )

        workspace.write_file(
            "first.txt",
            "b" * 10
        )

        self.assertEqual(
            workspace.get_usage().total_bytes,
            10
        )

    def test_entry_limit(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_entries=2
            )
        )

        workspace.write_file(
            "src/app.py",
            "example"
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "extra.txt",
                "example"
            )

        self.assertEqual(
            workspace.get_usage().entries,
            2
        )

    def test_depth_limit(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_depth=2
            )
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "a/b/c.txt",
                "example"
            )

    def test_path_length_limit(self):

        workspace = WorkspaceManager(
            self.base / "limited",
            WorkspaceLimits(
                max_path_length=10
            )
        )

        with self.assertRaises(
            WorkspaceLimitError
        ):

            workspace.write_file(
                "verylongname.txt",
                "example"
            )

    def test_binary_file_rejected(self):

        target = (
            self.workspace.root / "binary.dat"
        )

        target.write_bytes(b"\xff\xfe")

        with self.assertRaises(WorkspaceError):

            self.workspace.read_file("binary.dat")

    def test_usage_accounting(self):

        self.workspace.write_file(
            "src/app.py",
            "12345"
        )

        self.workspace.write_file(
            "README.md",
            "123"
        )

        usage = self.workspace.get_usage()

        self.assertEqual(usage.total_bytes, 8)
        self.assertEqual(usage.entries, 3)

    def test_failed_write_preserves_original(self):

        self.workspace.write_file(
            "app.py",
            "original"
        )

        with patch(
            "sandbox.workspace_manager.os.replace",
            side_effect=OSError("Simulated failure")
        ):

            with self.assertRaises(WorkspaceError):

                self.workspace.write_file(
                    "app.py",
                    "replacement"
                )

        self.assertEqual(
            self.workspace.read_file(
                "app.py"
            )["content"],
            "original"
        )

        self.assertEqual(
            len(self.workspace.list_files()),
            1
        )

    def test_failed_write_cleans_directories(self):

        with patch(
            "sandbox.workspace_manager.os.replace",
            side_effect=OSError("Simulated failure")
        ):
            
            with self.assertRaises(WorkspaceError):

                self.workspace.write_file(
                    "src/utils/app.py",
                    "example"
                )

        self.assertEqual(
            self.workspace.list_files(),
            []
        )


if __name__ == "__main__":
    unittest.main()
