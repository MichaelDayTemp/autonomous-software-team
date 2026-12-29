
import os
import re
import stat
import tempfile

from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from threading import RLock


class WorkspaceError(ValueError):
    """Base exception for workspace operations."""


class WorkspaceSecurityError(WorkspaceError):
    """Raised when a filesystem boundary is violated."""


class WorkspaceLimitError(WorkspaceError):
    """Raised when a workspace resource limit is exceeded."""


@dataclass(frozen=True)
class WorkspaceLimits:

    max_file_bytes: int = 64 * 1024
    max_workspace_bytes: int = 2 * 1024 * 1024
    max_entries: int = 200
    max_depth: int = 8
    max_path_length: int = 240

    def __post_init__(self):

        for value in (
            self.max_file_bytes,
            self.max_workspace_bytes,
            self.max_entries,
            self.max_depth,
            self.max_path_length
        ):
            if type(value) is not int or value < 1:
                raise ValueError(
                    "Workspace limits must be positive integers."
                )


@dataclass(frozen=True)
class WorkspaceUsage:

    total_bytes: int
    entries: int


def workspace_operation(function):
    """Serialize operations and normalize filesystem errors."""

    @wraps(function)
    def wrapper(self, *args, **kwargs):

        with self._lock:

            try:
                return function(self, *args, **kwargs)

            except OSError as error:
                raise WorkspaceError(
                    f"Filesystem operation failed: "
                    f"{type(error).__name__}"
                ) from error

            except UnicodeError as error:
                raise WorkspaceError(
                    "Only valid UTF-8 text is supported."
                ) from error

    return wrapper



class WorkspaceManager:

    def __init__(
        self,
        root: str | Path,
        limits: WorkspaceLimits | None = None
    ):

        self.limits = limits or WorkspaceLimits()
        self._lock = RLock()

        root = Path(root)

        if root.is_symlink():
            raise WorkspaceSecurityError(
                "Workspace root cannot be a symbolic link."
            )

        root.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700
        )

        self._root = root.resolve(strict=True)

        if not self._root.is_dir():
            raise WorkspaceError(
                "Workspace root must be a directory."
            )

    @property
    def root(self) -> Path:
        return self._root

    def _validate_parts(
        self,
        relative_path: str
    ) -> tuple[str, ...]:

        if not isinstance(relative_path, str):
            raise WorkspaceSecurityError(
                "Path must be a string."
            )

        if relative_path == ".":
            return ()

        if not relative_path:
            raise WorkspaceSecurityError(
                "Path cannot be empty."
            )

        if len(relative_path) > self.limits.max_path_length:
            raise WorkspaceLimitError(
                "Path length limit exceeded."
            )

        if relative_path.startswith("/"):
            raise WorkspaceSecurityError(
                "Absolute paths are prohibited."
            )

        parts = relative_path.split("/")

        if len(parts) > self.limits.max_depth:
            raise WorkspaceLimitError(
                "Path depth limit exceeded."
            )

        for part in parts:

            if part in ("", ".", ".."):
                raise WorkspaceSecurityError(
                    "Invalid path component."
                )

            if not re.fullmatch(
                r"[A-Za-z0-9_][A-Za-z0-9_.-]*",
                part
            ):
                raise WorkspaceSecurityError(
                    "Unsupported path component."
                )

        return tuple(parts)

    def _inspect(
        self,
        path: Path
    ) -> os.stat_result | None:

        try:
            metadata = path.lstat()

        except FileNotFoundError:
            return None

        if stat.S_ISLNK(metadata.st_mode):
            raise WorkspaceSecurityError(
                "Symbolic links are prohibited."
            )

        if stat.S_ISREG(metadata.st_mode):

            if metadata.st_nlink != 1:
                raise WorkspaceSecurityError(
                    "Hard-linked files are prohibited."
                )

        elif not stat.S_ISDIR(metadata.st_mode):

            raise WorkspaceSecurityError(
                "Special filesystem objects are prohibited."
            )

        return metadata

    def _resolve_path(
        self,
        relative_path: str
    ) -> Path:

        parts = self._validate_parts(relative_path)

        root_metadata = self._inspect(self.root)

        if (
            root_metadata is None
            or not stat.S_ISDIR(root_metadata.st_mode)
        ):
            raise WorkspaceSecurityError(
                "Workspace root is unavailable."
            )

        current = self.root

        for index, part in enumerate(parts):

            current = current / part
            metadata = self._inspect(current)

            if (
                metadata is not None
                and index < len(parts) - 1
                and not stat.S_ISDIR(metadata.st_mode)
            ):
                raise WorkspaceError(
                    "Parent path is not a directory."
                )

        resolved = current.resolve(strict=False)

        if not resolved.is_relative_to(self.root):
            raise WorkspaceSecurityError(
                "Path escapes the workspace."
            )

        return resolved

    
    def _scan_workspace(
        self
    ) -> tuple[WorkspaceUsage, list[dict]]:

        entries = []
        total_bytes = 0

        def scan(directory: Path):

            nonlocal total_bytes

            for child in directory.iterdir():

                relative = child.relative_to(
                    self.root
                ).as_posix()

                self._validate_parts(relative)

                metadata = self._inspect(child)

                if metadata is None:
                    raise WorkspaceError(
                        "Workspace changed during inspection."
                    )

                if len(entries) >= self.limits.max_entries:
                    raise WorkspaceLimitError(
                        "Workspace entry limit exceeded."
                    )

                is_directory = stat.S_ISDIR(
                    metadata.st_mode
                )

                if is_directory:

                    entries.append({
                        "path": relative,
                        "type": "directory",
                        "size_bytes": 0
                    })

                    scan(child)

                else:

                    size = metadata.st_size

                    if size > self.limits.max_file_bytes:
                        raise WorkspaceLimitError(
                            "Individual file size limit exceeded."
                        )

                    total_bytes += size

                    if (
                        total_bytes
                        > self.limits.max_workspace_bytes
                    ):
                        raise WorkspaceLimitError(
                            "Workspace byte limit exceeded."
                        )

                    entries.append({
                        "path": relative,
                        "type": "file",
                        "size_bytes": size
                    })

        self._resolve_path(".")
        scan(self.root)

        usage = WorkspaceUsage(
            total_bytes=total_bytes,
            entries=len(entries)
        )

        return usage, entries

    @workspace_operation
    def get_usage(self) -> WorkspaceUsage:

        usage, _ = self._scan_workspace()

        return usage

    @workspace_operation
    def snapshot(self) -> dict[str, str]:

        _, entries = self._scan_workspace()

        files = {}

        for entry in entries:

            if entry["type"] == "file":

                result = self.read_file(
                    entry["path"]
                )

                files[entry["path"]] = (
                    result["content"]
                )

        return files

    @workspace_operation
    def list_files(
        self,
        path: str = "."
    ) -> list[dict]:

        target = self._resolve_path(path)

        if not target.is_dir():
            raise WorkspaceError(
                "Requested path is not a directory."
            )

        _, entries = self._scan_workspace()

        return sorted(
            [
                entry
                for entry in entries
                if (
                    target == self.root
                    or (
                        (self.root / entry["path"]) != target
                        and (self.root / entry["path"])
                        .is_relative_to(target)
                    )
                )
            ],
            key=lambda entry: entry["path"]
        )

    @workspace_operation
    def read_file(
        self,
        path: str
    ) -> dict:

        target = self._resolve_path(path)

        metadata = self._inspect(target)

        if (
            metadata is None
            or not stat.S_ISREG(metadata.st_mode)
        ):
            raise WorkspaceError(
                "Requested file does not exist."
            )

        if metadata.st_size > self.limits.max_file_bytes:
            raise WorkspaceLimitError(
                "File size limit exceeded."
            )

        with target.open("rb") as file:

            data = file.read(
                self.limits.max_file_bytes + 1
            )

        if len(data) > self.limits.max_file_bytes:
            raise WorkspaceLimitError(
                "File size limit exceeded."
            )

        return {
            "path": target.relative_to(
                self.root
            ).as_posix(),
            "content": data.decode("utf-8"),
            "size_bytes": len(data)
        }

    @workspace_operation
    def write_file(
        self,
        path: str,
        content: str
    ) -> dict:

        target = self._resolve_path(path)

        if target == self.root:
            raise WorkspaceError(
                "Cannot write to the workspace root."
            )

        if not isinstance(content, str):
            raise WorkspaceError(
                "File content must be a string."
            )

        data = content.encode("utf-8")

        if len(data) > self.limits.max_file_bytes:
            raise WorkspaceLimitError(
                "File size limit exceeded."
            )

        metadata = self._inspect(target)

        existed = metadata is not None

        if existed and not stat.S_ISREG(metadata.st_mode):
            raise WorkspaceError(
                "Destination is not a regular file."
            )

        old_size = metadata.st_size if existed else 0

        usage, _ = self._scan_workspace()

        projected_size = (
            usage.total_bytes
            - old_size
            + len(data)
        )

        if projected_size > self.limits.max_workspace_bytes:
            raise WorkspaceLimitError(
                "Workspace byte limit exceeded."
            )

        missing_directories = []

        parent = target.parent

        while parent != self.root and not parent.exists():

            missing_directories.append(parent)
            parent = parent.parent

        projected_entries = (
            usage.entries
            + len(missing_directories)
            + (0 if existed else 1)
        )

        if projected_entries > self.limits.max_entries:
            raise WorkspaceLimitError(
                "Workspace entry limit exceeded."
            )

        created_directories = []
        temporary_path = None
        committed = False

        try:

            for directory in reversed(missing_directories):

                directory.mkdir(mode=0o700)
                created_directories.append(directory)

            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=target.parent,
                prefix="workspace_tmp_",
                delete=False
            ) as temporary_file:

                temporary_path = Path(
                    temporary_file.name
                )

                temporary_file.write(data)

            os.replace(temporary_path, target)

            committed = True

        finally:

            try:

                if temporary_path is not None:
                    temporary_path.unlink(
                        missing_ok=True
                    )

            finally:

                if not committed:

                    for directory in reversed(
                        created_directories
                    ):

                        try:
                            directory.rmdir()

                        except OSError:
                            pass

        return {
            "path": target.relative_to(
                self.root
            ).as_posix(),
            "size_bytes": len(data),
            "created": not existed,
            "modified": existed
        }

