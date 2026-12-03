"""Isolated CLI execution: argv arrays only, minimal environment, bounded output.

Memory bounding through ``RLIMIT_AS`` is not reliable on macOS and is not set.
Process-group kill and CPU/file-size limits are enforced.
"""

from __future__ import annotations

import hashlib
import os
import resource
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..errors import BackendUnavailable, DeadlineExceeded, PolicyDenied
from ..policy import validate_cli_input

BASE_ENV = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
DEFAULT_MAX_OUTPUT = 65536


@dataclass
class RunResult:
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    timed_out: bool
    duration_ms: float


def require_profile(profile: dict[str, Any], binding: dict[str, Any]) -> None:
    if profile.get("revision") != binding.get("profile_revision"):
        raise BackendUnavailable(
            "installed CLI profile revision does not match the approved binding"
        )
    binary = profile.get("binary")
    if not isinstance(binary, str) or not os.path.isabs(binary):
        raise BackendUnavailable("CLI profile binary must be an absolute path")
    if not os.access(binary, os.X_OK):
        raise BackendUnavailable("CLI profile binary is not executable")
    working_dir = profile.get("working_dir")
    if not isinstance(working_dir, str) or not os.path.isabs(working_dir):
        raise BackendUnavailable("CLI profile working directory must be absolute")
    if not os.path.isdir(working_dir):
        raise BackendUnavailable("CLI profile working directory is missing")


def build_argv(profile: dict[str, Any], input_value: dict[str, Any]) -> list[str]:
    """Validate slots again and assemble a literal argv array (never a shell string)."""
    validate_cli_input(profile, input_value)
    argv: list[str] = []
    for slot in profile["args"]:
        value = input_value.get(slot["name"])
        if value is None:
            continue
        if slot.get("kind") == "flag":
            argv.extend([slot["flag"], value])
        elif slot.get("kind") == "positional":
            argv.append(value)
        else:
            raise PolicyDenied("executable profile slot kind is invalid")
    return argv


def _limits(timeout_seconds: int, max_output: int, cpu_seconds: int):
    def apply() -> None:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (max_output * 2, max_output * 2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        except (ValueError, OSError):
            pass

    return apply


def run_cli(
    profile: dict[str, Any],
    input_value: dict[str, Any],
    *,
    timeout_seconds: float,
) -> RunResult:
    argv = [profile["binary"], *build_argv(profile, input_value)]
    max_output = int(profile.get("max_output_bytes", DEFAULT_MAX_OUTPUT))
    env = dict(BASE_ENV)
    for name in profile.get("env") or []:
        if name in os.environ:
            env[name] = os.environ[name]
    started = time.monotonic()
    process = subprocess.Popen(
        argv,
        shell=False,
        cwd=profile["working_dir"],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        preexec_fn=_limits(int(timeout_seconds) + 1, max_output, int(timeout_seconds) + 1),
    )
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate()
    duration_ms = (time.monotonic() - started) * 1000
    if timed_out:
        raise DeadlineExceeded(
            "CLI process exceeded the deadline",
            detail={"duration_ms": round(duration_ms, 2)},
        )
    if len(stdout) > max_output:
        raise BackendUnavailable("CLI output exceeded the bounded size")
    return RunResult(
        exit_code=process.returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=False,
        duration_ms=duration_ms,
    )


def binary_digest(path: str) -> str | None:
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def binary_metadata(profile: dict[str, Any]) -> dict[str, Any]:
    binary = profile.get("binary")
    path = Path(binary) if isinstance(binary, str) else None
    return {
        "profile": profile.get("name"),
        "revision": profile.get("revision"),
        "binary": binary,
        "binary_sha256": binary_digest(binary) if isinstance(binary, str) else None,
        "binary_mtime": path.stat().st_mtime if path and path.exists() else None,
    }
