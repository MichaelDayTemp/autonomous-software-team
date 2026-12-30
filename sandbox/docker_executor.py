
import json
import math
import os
import selectors
import shutil
import subprocess
import tempfile
import time

from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from sandbox.workspace_manager import WorkspaceManager

from orchestration.budget import TaskBudget


class ExecutionError(ValueError):
    """Raised when the execution infrastructure fails."""

class InfrastructureFailure(RuntimeError):
    """Execution must stop because infrastructure is unsafe."""


@dataclass(frozen=True)
class ExecutionLimits:

    timeout_seconds: float = 15.0

    memory_mb: int = 256
    cpus: float = 0.5
    pids_limit: int = 64

    tmpfs_mb: int = 16
    max_output_bytes: int = 32 * 1024

    def __post_init__(self):

        for value in (
            self.memory_mb,
            self.pids_limit,
            self.tmpfs_mb,
            self.max_output_bytes
        ):

            if type(value) is not int or value < 1:
                raise ValueError(
                    "Integer limits must be positive."
                )

        for value in (
            self.timeout_seconds,
            self.cpus
        ):

            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(
                    "Numeric limits must be finite and positive."
                )


class ExecutionResult(BaseModel):

    status: Literal[
        "completed",
        "timed_out",
        "output_limit_exceeded",
        "resource_limit_exceeded",
        "infrastructure_error"
    ]

    exit_code: int | None

    stdout: str
    stderr: str

    duration_seconds: float

    output_truncated: bool = False

    error: str | None = None

    @property
    def succeeded(self) -> bool:

        return (
            self.status == "completed"
            and self.exit_code == 0
        )


@dataclass(frozen=True)
class ProcessCapture:

    return_code: int
    stdout: str
    stderr: str

    timed_out: bool
    output_limit_exceeded: bool



def capture_process(
    command: list[str],
    timeout_seconds: float,
    max_output_bytes: int,
    env: dict[str, str]
) -> ProcessCapture:

    stdout = bytearray()
    stderr = bytearray()

    timed_out = False
    output_limit_exceeded = False

    deadline = (
        time.monotonic() + timeout_seconds
    )

    with subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=env
    ) as process:

        try:

            with selectors.DefaultSelector() as selector:

                selector.register(
                    process.stdout,
                    selectors.EVENT_READ,
                    stdout
                )

                selector.register(
                    process.stderr,
                    selectors.EVENT_READ,
                    stderr
                )

                while selector.get_map():

                    remaining = (
                        deadline - time.monotonic()
                    )

                    if remaining <= 0:

                        timed_out = True
                        break

                    events = selector.select(
                        timeout=min(remaining, 0.1)
                    )

                    for key, _ in events:

                        chunk = os.read(
                            key.fd,
                            4096
                        )

                        if not chunk:

                            selector.unregister(
                                key.fileobj
                            )

                            continue

                        available = (
                            max_output_bytes
                            - len(stdout)
                            - len(stderr)
                        )

                        key.data.extend(
                            chunk[:available]
                        )

                        if len(chunk) > available:

                            output_limit_exceeded = True
                            break

                    if output_limit_exceeded:
                        break

                if (
                    not timed_out
                    and not output_limit_exceeded
                ):

                    try:

                        process.wait(
                            timeout=max(
                                0,
                                deadline - time.monotonic()
                            )
                        )

                    except subprocess.TimeoutExpired:

                        timed_out = True

        finally:

            if process.poll() is None:

                process.kill()
                process.wait()

        return ProcessCapture(
            return_code=process.returncode,

            stdout=stdout.decode(
                "utf-8",
                errors="replace"
            ),

            stderr=stderr.decode(
                "utf-8",
                errors="replace"
            ),

            timed_out=timed_out,

            output_limit_exceeded=(
                output_limit_exceeded
            )
        )



class DockerExecutor:

    IMAGE = "autonomous-python-sandbox:1.0"

    CONTROL_TIMEOUT = 15

    def __init__(
        self,
        workspace: WorkspaceManager,
        limits: ExecutionLimits | None = None,
        socket_path: str | Path | None = None,
        budget: TaskBudget | None = None
    ):

        self.workspace = workspace

        self.limits = (
            limits or ExecutionLimits()
        )

        self._lock = Lock()
        self._blocked = False

        self.docker_binary = (
            shutil.which("docker") or "docker"
        )

        if socket_path is None:

            desktop_socket = (
                Path.home()
                / ".docker/run/docker.sock"
            )

            socket_path = (
                desktop_socket
                if desktop_socket.exists()
                else "/var/run/docker.sock"
            )

        socket_path = Path(socket_path)

        if not socket_path.is_absolute():
            raise ValueError(
                "Docker socket must be an absolute path."
            )

        self.docker_host = (
            f"unix://{socket_path}"
        )

        self._env = {
            "PATH": os.environ.get(
                "PATH",
                "/usr/local/bin:/usr/bin:/bin"
            ),
            "HOME": str(Path.home()),
            "LANG": "C"
        }

        self.budget = budget

    def _docker_command(
        self,
        config_directory: Path,
        *arguments: str
    ) -> list[str]:

        return [
            self.docker_binary,
            "--config",
            str(config_directory),
            "--host",
            self.docker_host,
            *arguments
        ]

    def _build_create_command(
        self,
        config_directory: Path,
        snapshot_directory: Path,
        container_name: str,
        script_path: str
    ) -> list[str]:

        limits = self.limits

        if any(
            character in str(snapshot_directory)
            for character in (",", '"', "\n")
        ):
            raise ExecutionError(
                "Unsupported snapshot directory name."
            )

        mount = (
            f"type=bind,"
            f"source={snapshot_directory},"
            f"target=/workspace,"
            f"readonly"
        )

        tmpfs = (
            "/tmp:rw,noexec,nosuid,nodev,"
            f"size={limits.tmpfs_mb}m,"
            "mode=1777"
        )

        return self._docker_command(
            config_directory,

            "create",

            "--name", container_name,

            "--label",
            "autonomous-software-team.sandbox=true",

            "--pull", "never",
            "--network", "none",
            "--read-only",

            "--cap-drop", "ALL",

            "--security-opt",
            "no-new-privileges=true",

            "--user", "10001:10001",

            "--memory",
            f"{limits.memory_mb}m",

            "--memory-swap",
            f"{limits.memory_mb}m",

            "--cpus",
            str(limits.cpus),

            "--pids-limit",
            str(limits.pids_limit),

            "--shm-size", "8m",

            "--tmpfs", tmpfs,

            "--mount", mount,

            "--workdir", "/workspace",

            "--log-driver", "none",

            "--restart", "no",

            "--no-healthcheck",

            self.IMAGE,

            f"/workspace/{script_path}"
        )

    def _control(
        self,
        config_directory: Path,
        *arguments: str
    ) -> subprocess.CompletedProcess:

        return subprocess.run(
            self._docker_command(
                config_directory,
                *arguments
            ),

            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,

            timeout=self.CONTROL_TIMEOUT,

            shell=False,

            env=self._env
        )

    def _cleanup(
        self,
        config_directory: Path,
        container_name: str
    ) -> bool:

        try:

            removed = self._control(
                config_directory,
                "rm",
                "--force",
                "--volumes",
                container_name
            )

            if removed.returncode == 0:
                return True

            remaining = self._control(
                config_directory,
                "ps",
                "--all",
                "--filter",
                f"name=^/{container_name}$",
                "--format",
                "{{.Names}}"
            )

            return (
                remaining.returncode == 0
                and not remaining.stdout.strip()
            )

        except (
            OSError,
            subprocess.TimeoutExpired
        ):

            return False

    
    def run_python(
        self,
        path: str
    ) -> ExecutionResult:

        with self._lock:

            if self._blocked:

                raise ExecutionError(
                    "Executor is blocked after an "
                    "uncertain container operation."
                )

            files = self.workspace.snapshot()

            if path not in files:

                raise ExecutionError(
                    "Requested script is not an "
                    "existing workspace file."
                )

            if not path.endswith(".py"):

                raise ExecutionError(
                    "Only Python scripts are supported."
                )

            try:

                result = self._execute_snapshot(
                    files,
                    path
                )

                return self._check_task_execution(result)

            except OSError as error:

                if self.budget is not None:

                    raise InfrastructureFailure(
                        "Execution filesystem operation failed."
                    ) from error

                raise ExecutionError(
                    "Execution filesystem operation "
                    f"failed: {type(error).__name__}"
                ) from error


    def capture_snapshot(self) -> dict[str, str]:
        """Capture one validated version of the workspace."""

        return self.workspace.snapshot()

    def run_harness(
        self,
        source: str,
        *,
        snapshot: dict[str, str] | None = None
    ) -> ExecutionResult:
        """
        Execute a trusted, application-generated harness.

        This method must never be registered directly
        as an LLM tool.
        """

        with self._lock:

            if self._blocked:

                if self.budget is not None:

                    raise InfrastructureFailure(
                        "Executor is blocked after an "
                        "uncertain container operation."
                    )

                raise ExecutionError(
                    "Executor is blocked after an "
                    "uncertain container operation."
                )

            files = (
                self.workspace.snapshot()
                if snapshot is None
                else dict(snapshot)
            )

            # Validate supplied snapshot paths before
            # the execution engine materializes them.
            for path, content in files.items():

                parts = self.workspace._validate_parts(path)

                if not parts or not isinstance(content, str):
                    raise ExecutionError(
                        "Invalid execution snapshot."
                    )

            harness_path = "_framework_harness.py"

            if any(
                path.split("/")[0].casefold()
                == harness_path.casefold()
                for path in files
            ):
                raise ExecutionError(
                    "Workspace conflicts with a "
                    "reserved harness path."
                )

            if len(source.encode("utf-8")) > 64 * 1024:
                raise ExecutionError(
                    "Test harness is too large."
                )

            files[harness_path] = source

            try:

                result = self._execute_snapshot(
                    files,
                    harness_path
                )

                return self._check_task_execution(result)

            except OSError as error:

                if self.budget is not None:

                    raise InfrastructureFailure(
                        "Execution filesystem operation failed."
                    ) from error

                raise ExecutionError(
                    "Harness execution filesystem "
                    f"failure: {type(error).__name__}"
                ) from error


    def _execute_snapshot(
        self,
        files: dict[str, str],
        script_path: str
    ) -> ExecutionResult:

        if self.budget is not None:

            self.budget.before_execution()

        started = time.monotonic()

        container_name = (
            f"autonomous-run-{uuid4().hex}"
        )

        with tempfile.TemporaryDirectory(
            prefix="execution_",
            dir=self.workspace.root.parent
        ) as directory:

            temporary_root = Path(
                directory
            ).resolve()

            config_directory = (
                temporary_root / "docker_config"
            )

            config_directory.mkdir(
                mode=0o700
            )

            snapshot_directory = (
                temporary_root / "snapshot"
            )

            snapshot_directory.mkdir()

            snapshot_directory.chmod(0o755)

            # Copy only validated text files.
            for relative_path, content in files.items():

                destination = (
                    snapshot_directory
                    / relative_path
                )

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                parent = destination.parent

                while parent != snapshot_directory:

                    parent.chmod(0o755)
                    parent = parent.parent

                destination.write_bytes(
                    content.encode("utf-8")
                )

                destination.chmod(0o644)

            command = self._build_create_command(
                config_directory,
                snapshot_directory,
                container_name,
                script_path
            )

            creation_attempted = False

            try:

                creation_attempted = True

                created = subprocess.run(
                    command,

                    stdin=subprocess.DEVNULL,

                    capture_output=True,
                    text=True,

                    timeout=self.CONTROL_TIMEOUT,

                    shell=False,
                    env=self._env
                )

                if created.returncode != 0:

                    result = ExecutionResult(
                        status="infrastructure_error",
                        exit_code=None,
                        stdout="",
                        stderr="",
                        duration_seconds=0,
                        error=(
                            "Docker could not create "
                            "the execution container."
                        )
                    )

                else:

                    result = self._start_container(
                        config_directory,
                        container_name
                    )

            except subprocess.TimeoutExpired:

                # The daemon might have received a
                # request even though the CLI timed out.
                self._blocked = True

                result = ExecutionResult(
                    status="infrastructure_error",
                    exit_code=None,
                    stdout="",
                    stderr="",
                    duration_seconds=0,
                    error=(
                        "Docker control operation timed "
                        "out. Inspect the container "
                        "before running again."
                    )
                )

            except OSError as error:

                result = ExecutionResult(
                    status="infrastructure_error",
                    exit_code=None,
                    stdout="",
                    stderr="",
                    duration_seconds=0,
                    error=(
                        "Docker operation failed: "
                        f"{type(error).__name__}"
                    )
                )

            finally:

                if creation_attempted:

                    cleaned = self._cleanup(
                        config_directory,
                        container_name
                    )

                    if not cleaned:

                        self._blocked = True

                        raise ExecutionError(
                            "Container cleanup could "
                            "not be confirmed: "
                            f"{container_name}"
                        )

            if self._blocked:

                if self.budget is not None:

                    raise InfrastructureFailure(
                        "Executor is blocked after an "
                        "uncertain container operation."
                    )
                
                raise ExecutionError(
                    "Docker operation was uncertain. "
                    "Inspect container: "
                    f"{container_name}"
                )

            return result.model_copy(
                update={
                    "duration_seconds": (
                        round(
                            time.monotonic() - started,
                            3
                        )
                    )
                }
            )

    def _start_container(
        self,
        config_directory: Path,
        container_name: str
    ) -> ExecutionResult:

        captured = capture_process(
            command=self._docker_command(
                config_directory,
                "start",
                "--attach",
                container_name
            ),

            timeout_seconds=(
                self.limits.timeout_seconds
            ),

            max_output_bytes=(
                self.limits.max_output_bytes
            ),

            env=self._env
        )

        if captured.timed_out:

            return ExecutionResult(
                status="timed_out",
                exit_code=None,
                stdout=captured.stdout,
                stderr=captured.stderr,
                duration_seconds=0,
                output_truncated=True
            )

        if captured.output_limit_exceeded:

            return ExecutionResult(
                status="output_limit_exceeded",
                exit_code=None,
                stdout=captured.stdout,
                stderr=captured.stderr,
                duration_seconds=0,
                output_truncated=True
            )

        inspected = self._control(
            config_directory,

            "inspect",
            "--format",
            "{{json .State}}",

            container_name
        )

        try:

            if inspected.returncode != 0:
                raise ValueError(
                    "Inspection failed."
                )

            state = json.loads(
                inspected.stdout
            )

            if state["Status"] != "exited":
                raise ValueError(
                    "Container did not exit normally."
                )

            if state.get("Error"):
                raise ValueError(
                    "Container runtime failure."
                )

            exit_code = state["ExitCode"]

            if type(exit_code) is not int:
                raise ValueError(
                    "Invalid exit code."
                )

        except (
            ValueError,
            KeyError,
            TypeError
        ):

            return ExecutionResult(
                status="infrastructure_error",
                exit_code=None,
                stdout="",
                stderr="",
                duration_seconds=0,
                error=(
                    "Container execution state "
                    "could not be verified."
                )
            )

        if (
            not state.get("OOMKilled", False)
            and captured.return_code != exit_code
        ):

            return ExecutionResult(
                status="infrastructure_error",
                exit_code=None,
                stdout=captured.stdout,
                stderr=captured.stderr,
                duration_seconds=0,
                error=(
                    "Docker CLI exit status does "
                    "not match the container state."
                )
            )

        status = (
            "resource_limit_exceeded"
            if state.get("OOMKilled", False)
            else "completed"
        )

        return ExecutionResult(
            status=status,
            exit_code=exit_code,
            stdout=captured.stdout,
            stderr=captured.stderr,
            duration_seconds=0
        )

    def _check_task_execution(
        self,
        result: ExecutionResult
    ) -> ExecutionResult:

        if self.budget is not None:

            if (
                self._blocked
                or result.status == "infrastructure_error"
            ):

                raise InfrastructureFailure(
                    "Docker execution infrastructure failed. "
                    "Stop autonomous development and inspect "
                    "the execution environment."
                )

        return result

