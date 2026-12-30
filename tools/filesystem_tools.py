
from tools.tool_registry import (
    ToolRegistry,
    ToolArguments
)

from sandbox.workspace_manager import WorkspaceManager


class ListFilesArguments(ToolArguments):

    path: str


class ReadFileArguments(ToolArguments):

    path: str


class WriteFileArguments(ToolArguments):

    path: str
    content: str


FILESYSTEM_TOOL_NAMES = (
    "list_files",
    "read_file",
    "write_file"
)


class FilesystemToolRegistry(ToolRegistry):

    def __init__(
        self,
        workspace: WorkspaceManager
    ):

        super().__init__()

        self.register(
            name="list_files",
            description=(
                "Recursively list files and directories "
                "inside the assigned workspace. "
                "Use '.' to list the entire workspace."
            ),
            schema=ListFilesArguments,
            function=workspace.list_files,
            requires_write=False
        )

        self.register(
            name="read_file",
            description=(
                "Read a UTF-8 text file inside the assigned "
                "workspace. Provide a relative file path."
            ),
            schema=ReadFileArguments,
            function=workspace.read_file,
            requires_write=False
        )

        self.register(
            name="write_file",
            description=(
                "Create or completely replace a UTF-8 text "
                "file inside the assigned workspace. "
                "Provide a relative file path and the "
                "complete desired file contents. "
                "Missing parent directories are created "
                "automatically."
            ),
            schema=WriteFileArguments,
            function=workspace.write_file,
            requires_write=True
        )
