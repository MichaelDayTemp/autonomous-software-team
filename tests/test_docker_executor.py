
import os
import subprocess
import sys
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionLimits,
    ExecutionResult,
    ExecutionError,
    capture_process
)


class TestDockerExecutor(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.base = Path(
            self.directory.name
        )

        self.workspace = WorkspaceManager(
            self.base / "workspace"
        )

        self.workspace.write_file(
            "app.py",
            "print(42)\n"
        )

        self.executor = DockerExecutor(
            self.workspace
        )

    def test_invalid_limits(self):

        for arguments in (
            {"timeout_seconds": 0},
            {"memory_mb": -1},
            {"cpus": 0},
            {"pids_limit": 0},
            {"tmpfs_mb": -1},
            {"max_output_bytes": 0},
            {"timeout_seconds": float("inf")}
        ):

            with self.subTest(arguments=arguments):

                with self.assertRaises(ValueError):

                    ExecutionLimits(
                        **arguments
                    )

    def test_snapshot_contains_validated_files(self):

        self.workspace.write_file(
            "src/helper.py",
            "example"
        )

        files = self.workspace.snapshot()

        self.assertEqual(
            files,
            {
                "app.py": "print(42)\n",
                "src/helper.py": "example"
            }
        )

    def test_snapshot_is_independent(self):

        files = self.workspace.snapshot()

        self.workspace.write_file(
            "app.py",
            "print(100)\n"
        )

        self.assertEqual(
            files["app.py"],
            "print(42)\n"
        )

    def test_invalid_script_path_rejected(self):

        for path in (
            "../outside.py",
            "/tmp/app.py",
            "missing.py",
            "-c"
        ):

            with self.subTest(path=path):

                with self.assertRaises(
                    ExecutionError
                ):

                    self.executor.run_python(
                        path
                    )

    def test_non_python_file_rejected(self):

        self.workspace.write_file(
            "README.md",
            "Documentation"
        )

        with self.assertRaises(ExecutionError):

            self.executor.run_python(
                "README.md"
            )

    def test_security_flags(self):

        command = (
            self.executor._build_create_command(
                self.base / "config",
                self.base / "snapshot",
                "test-container",
                "app.py"
            )
        )

        expected_flags = {
            "--read-only": None,
            "--network": "none",
            "--cap-drop": "ALL",
            "--security-opt":
                "no-new-privileges=true",
            "--user": "10001:10001",
            "--memory": "256m",
            "--memory-swap": "256m",
            "--cpus": "0.5",
            "--pids-limit": "64",
            "--pull": "never",
            "--log-driver": "none"
        }

        for flag, expected in expected_flags.items():

            with self.subTest(flag=flag):

                self.assertIn(flag, command)

                if expected is not None:

                    self.assertEqual(
                        command[
                            command.index(flag) + 1
                        ],
                        expected
                    )

        self.assertNotIn(
            "--privileged",
            command
        )

        self.assertEqual(
            command[-1],
            "/workspace/app.py"
        )

    def test_only_snapshot_is_mounted(self):

        snapshot = self.base / "snapshot"

        command = (
            self.executor._build_create_command(
                self.base / "config",
                snapshot,
                "test-container",
                "app.py"
            )
        )

        mount = command[
            command.index("--mount") + 1
        ]

        self.assertIn(
            f"source={snapshot}",
            mount
        )

        self.assertIn(
            "target=/workspace",
            mount
        )

        self.assertIn(
            "readonly",
            mount
        )

        self.assertNotIn(
            str(self.workspace.root),
            mount
        )

        self.assertEqual(
            command.count("--mount"),
            1
        )

    def test_result_success_property(self):

        result = ExecutionResult(
            status="completed",
            exit_code=0,
            stdout="42\n",
            stderr="",
            duration_seconds=0.1
        )

        self.assertTrue(
            result.succeeded
        )

        failed = result.model_copy(
            update={"exit_code": 1}
        )

        self.assertFalse(
            failed.succeeded
        )

    @patch("sandbox.docker_executor.subprocess.run")
    def test_cleanup_after_timeout(
        self,
        mock_run
    ):

        mock_run.return_value = (
            subprocess.CompletedProcess(
                args=[],
                returncode=0,
                stdout="container-id",
                stderr=""
            )
        )

        result = ExecutionResult(
            status="timed_out",
            exit_code=None,
            stdout="",
            stderr="",
            duration_seconds=0
        )

        with patch.object(
            self.executor,
            "_start_container",
            return_value=result
        ):

            with patch.object(
                self.executor,
                "_cleanup",
                return_value=True
            ) as cleanup:

                actual = (
                    self.executor.run_python(
                        "app.py"
                    )
                )

                cleanup.assert_called_once()

                self.assertEqual(
                    actual.status,
                    "timed_out"
                )

    @patch("sandbox.docker_executor.subprocess.run")
    def test_cleanup_failure_blocks_executor(
        self,
        mock_run
    ):

        mock_run.return_value = (
            subprocess.CompletedProcess(
                args=[],
                returncode=0,
                stdout="container-id",
                stderr=""
            )
        )

        result = ExecutionResult(
            status="completed",
            exit_code=0,
            stdout="42\n",
            stderr="",
            duration_seconds=0
        )

        with patch.object(
            self.executor,
            "_start_container",
            return_value=result
        ):

            with patch.object(
                self.executor,
                "_cleanup",
                return_value=False
            ):

                with self.assertRaises(
                    ExecutionError
                ):

                    self.executor.run_python(
                        "app.py"
                    )

        with self.assertRaises(ExecutionError):

            self.executor.run_python(
                "app.py"
            )

        # No second Docker creation was attempted.
        self.assertEqual(
            mock_run.call_count,
            1
        )

    def test_capture_stdout_and_stderr(self):

        result = capture_process(
            command=[
                sys.executable,
                "-c",
                "import sys; "
                "print('hello'); "
                "print('error', file=sys.stderr)"
            ],

            timeout_seconds=5,
            max_output_bytes=1024,

            env=os.environ.copy()
        )

        self.assertEqual(
            result.stdout,
            "hello\n"
        )

        self.assertEqual(
            result.stderr,
            "error\n"
        )

        self.assertFalse(
            result.timed_out
        )

    def test_capture_timeout(self):

        result = capture_process(
            command=[
                sys.executable,
                "-c",
                "import time; time.sleep(10)"
            ],

            timeout_seconds=0.5,
            max_output_bytes=1024,

            env=os.environ.copy()
        )

        self.assertTrue(
            result.timed_out
        )

    def test_capture_output_limit(self):

        result = capture_process(
            command=[
                sys.executable,
                "-c",
                "print('x' * 10000)"
            ],

            timeout_seconds=5,
            max_output_bytes=128,

            env=os.environ.copy()
        )

        self.assertTrue(
            result.output_limit_exceeded
        )

        self.assertLessEqual(
            len(result.stdout)
            + len(result.stderr),
            128
        )


    def test_harness_added_to_snapshot(self):

        with patch.object(
            self.executor,
            "_execute_snapshot"
        ) as execute:

            self.executor.run_harness(
                "print('harness')"
            )

            files, path = execute.call_args.args

            self.assertEqual(
                path,
                "_framework_harness.py"
            )

            self.assertEqual(
                files[path],
                "print('harness')"
            )

            self.assertIn("app.py", files)

        self.assertNotIn(
            "_framework_harness.py",
            self.workspace.snapshot()
        )

    def test_harness_reserved_path_rejected(self):

        self.workspace.write_file(
            "_framework_harness.py",
            "print('collision')"
        )

        with self.assertRaises(ExecutionError):

            self.executor.run_harness(
                "print('trusted')"
            )

    def test_harness_snapshot_not_modified(self):

        snapshot = self.workspace.snapshot()

        with patch.object(
            self.executor,
            "_execute_snapshot"
        ):

            self.executor.run_harness(
                "print('harness')",
                snapshot=snapshot
            )

        self.assertNotIn(
            "_framework_harness.py",
            snapshot
        )

    def test_harness_rejects_invalid_snapshot_path(self):

        with self.assertRaises(ValueError):

            self.executor.run_harness(
                "print('harness')",
                snapshot={
                    "../outside.py": "print(42)"
                }
            )


if __name__ == "__main__":
    unittest.main()
