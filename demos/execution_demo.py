
import json

from pathlib import Path
from tempfile import TemporaryDirectory

from sandbox.workspace_manager import WorkspaceManager

from sandbox.docker_executor import (
    DockerExecutor,
    ExecutionLimits
)

from tools.execution_tools import (
    ExecutionToolRegistry
)


def main():

    workspace_parent = (
        Path(__file__).resolve().parent.parent
        / "workspaces"
    )

    workspace_parent.mkdir(
        exist_ok=True,
        mode=0o700
    )

    with TemporaryDirectory(
        dir=workspace_parent,
        prefix="execution_demo_"
    ) as directory:

        workspace = WorkspaceManager(
            directory
        )

        workspace.write_file(
            "calculator.py",
            "def add(a, b):\n"
            "    return a + b\n\n"
            "print(add(3, 4))\n"
        )

        workspace.write_file(
            "broken.py",
            "print(10 / 0)\n"
        )

        workspace.write_file(
            "slow.py",
            "import time\n"
            "print('Starting')\n"
            "time.sleep(60)\n"
        )

        executor = DockerExecutor(
            workspace=workspace,

            limits=ExecutionLimits(
                timeout_seconds=5
            )
        )

        registry = ExecutionToolRegistry(
            executor
        )

        for path in (
            "calculator.py",
            "broken.py",
            "slow.py"
        ):

            print(f"\nExecuting {path}")

            result = registry.execute(
                name="run_python",

                arguments=json.dumps({
                    "path": path
                }),

                allow_writes=True
            )

            print(
                json.dumps(
                    result,
                    indent=2
                )
            )

        print("\nAttempting unauthorized execution")

        result = registry.execute(
            name="run_python",

            arguments=json.dumps({
                "path": "calculator.py"
            }),

            allow_writes=False
        )

        print(
            json.dumps(
                result,
                indent=2
            )
        )


if __name__ == "__main__":
    main()
