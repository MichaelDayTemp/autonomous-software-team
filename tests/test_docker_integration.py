
import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionLimits
)


@unittest.skipUnless(
    os.environ.get("RUN_DOCKER_TESTS") == "1",
    "Docker integration tests are opt-in."
)
class TestDockerIntegration(unittest.TestCase):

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

        self.executor = DockerExecutor(
            self.workspace,

            limits=ExecutionLimits(
                timeout_seconds=10
            )
        )

    def run_script(self, content):

        self.workspace.write_file(
            "app.py",
            content
        )

        return self.executor.run_python(
            "app.py"
        )

    def test_successful_execution(self):

        result = self.run_script(
            "print(3 + 4)\n"
        )

        self.assertTrue(
            result.succeeded,
            result.model_dump()
        )

        self.assertEqual(
            result.stdout,
            "7\n"
        )

    def test_python_exception(self):

        result = self.run_script(
            "print(1 / 0)\n"
        )

        self.assertEqual(
            result.status,
            "completed"
        )

        self.assertNotEqual(
            result.exit_code,
            0
        )

        self.assertIn(
            "ZeroDivisionError",
            result.stderr
        )

    def test_non_root_execution(self):

        result = self.run_script(
            "import os\n"
            "print(os.getuid())\n"
        )

        self.assertTrue(
            result.succeeded
        )

        self.assertEqual(
            result.stdout.strip(),
            "10001"
        )

    def test_readonly_workspace(self):

        self.workspace.write_file(
            "protected.txt",
            "Original contents"
        )

        result = self.run_script(
            "from pathlib import Path\n"
            "try:\n"
            "    Path('/workspace/protected.txt')"
            ".write_text('Modified')\n"
            "except OSError:\n"
            "    print('Write denied')\n"
            "else:\n"
            "    raise AssertionError('Write allowed')\n"
        )

        self.assertTrue(
            result.succeeded
        )

        self.assertIn(
            "Write denied",
            result.stdout
        )

        self.assertEqual(
            self.workspace.read_file(
                "protected.txt"
            )["content"],
            "Original contents"
        )


    def test_network_isolation(self):

        result = self.run_script(
            "import socket\n"
            "import errno\n"
            "\n"
            "print('Interfaces:', socket.if_nameindex())\n"
            "\n"
            "with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:\n"
            "    try:\n"
            "        sock.connect(('1.1.1.1', 443))\n"
            "    except OSError as error:\n"
            "        assert error.errno in (\n"
            "            errno.ENETUNREACH,\n"
            "            errno.EHOSTUNREACH\n"
            "        ), error\n"
            "        print('Network isolated')\n"
            "    else:\n"
            "        raise AssertionError('External route available')\n"
        )

        self.assertTrue(
            result.succeeded,
            result.model_dump()
        )

        self.assertIn(
            "Network isolated",
            result.stdout
        )

    def test_temporary_storage(self):

        result = self.run_script(
            "from pathlib import Path\n"
            "path = Path('/tmp/example.txt')\n"
            "path.write_text('Temporary data')\n"
            "print(path.read_text())\n"
        )

        self.assertTrue(
            result.succeeded
        )

        self.assertEqual(
            result.stdout.strip(),
            "Temporary data"
        )

        result = self.run_script(
            "from pathlib import Path\n"
            "assert not Path('/tmp/example.txt').exists()\n"
        )

        self.assertTrue(
            result.succeeded
        )

    def test_timeout_and_cleanup(self):

        self.executor = DockerExecutor(
            self.workspace,

            limits=ExecutionLimits(
                timeout_seconds=3
            )
        )

        result = self.run_script(
            "import time\n"
            "time.sleep(60)\n"
        )

        self.assertEqual(
            result.status,
            "timed_out"
        )

        # Inspect the same Docker daemon used
        # by the executor.
        with TemporaryDirectory() as directory:

            remaining = self.executor._control(
                Path(directory),
                "ps",
                "--all",
                "--filter",
                "label=autonomous-software-team.sandbox=true",
                "--format",
                "{{.Names}}"
            )

        self.assertEqual(
            remaining.returncode,
            0
        )

        self.assertEqual(
            remaining.stdout.strip(),
            ""
        )

    def test_output_limit(self):

        self.executor = DockerExecutor(
            self.workspace,

            limits=ExecutionLimits(
                max_output_bytes=1024
            )
        )

        result = self.run_script(
            "print('x' * 100000)\n"
        )

        self.assertEqual(
            result.status,
            "output_limit_exceeded"
        )

        self.assertTrue(
            result.output_truncated
        )

        self.assertLessEqual(
            len(result.stdout.encode("utf-8")),
            1024
        )


if __name__ == "__main__":
    unittest.main()
