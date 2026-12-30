
import json

from pathlib import Path
from tempfile import TemporaryDirectory

from tools.filesystem_tools import FilesystemToolRegistry
from sandbox.workspace_manager import WorkspaceManager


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
        prefix="demo_",
        dir=workspace_parent
    ) as directory:

        workspace = WorkspaceManager(directory)

        registry = FilesystemToolRegistry(workspace)

        def execute(
            name,
            arguments,
            allow_writes=False
        ):

            result = registry.execute(
                name=name,
                arguments=json.dumps(arguments),
                allow_writes=allow_writes
            )

            print(f"\nTool: {name}")

            print(
                json.dumps(
                    result,
                    indent=2
                )
            )

            return result

        execute(
            "write_file",
            {
                "path": "src/calculator.py",
                "content": (
                    "def add(a, b):\n"
                    "    return a + b\n"
                )
            },
            allow_writes=True
        )

        execute(
            "list_files",
            {"path": "."}
        )

        execute(
            "read_file",
            {"path": "src/calculator.py"}
        )

        execute(
            "write_file",
            {
                "path": "unauthorized.py",
                "content": "print('hello')"
            },
            allow_writes=False
        )

        execute(
            "read_file",
            {"path": "../outside.txt"}
        )

        print("\nWorkspace usage:")

        print(workspace.get_usage())

        print("\nActual filesystem state:")

        for entry in workspace.list_files():
            print(entry["path"])


if __name__ == "__main__":
    main()
