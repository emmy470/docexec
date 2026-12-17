"""Run a command in a subprocess with a timeout and truncated output."""

from __future__ import annotations

import locale
import os
import signal
import subprocess
import time
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

OUTPUT_LIMIT = 8192
_IS_WINDOWS = os.name == "nt"


@dataclass(slots=True)
class Execution:
    """Raw process outcome before assertions are applied."""

    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False


def truncate_tail(text: str, limit: int = OUTPUT_LIMIT) -> str:
    """Trim output to the last ``limit`` UTF-8 bytes."""
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    tail = raw[-limit:].decode("utf-8", errors="ignore")
    skipped = len(raw) - len(tail.encode("utf-8"))
    return f"[... truncated {skipped} bytes ...]\n{tail}"


def decode_output(raw: bytes) -> str:
    """Decode captured output as UTF-8, with a Windows locale/OEM fallback."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = ""
        if _IS_WINDOWS:
            for encoding in (locale.getpreferredencoding(False), "oem"):
                try:
                    text = raw.decode(encoding)
                    break
                except (LookupError, UnicodeDecodeError):
                    continue
        if not text:
            text = raw.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def resolve_cwd(root: Path, value: str | None) -> Path:
    """Resolve a block working directory and keep it inside the repository."""
    resolved_root = root.resolve()
    if value is None or value == ".":
        return resolved_root
    candidate = (resolved_root / value).resolve()
    if not candidate.is_relative_to(resolved_root):
        raise ValueError(f"cwd must stay inside the repository root: {value}")
    if not candidate.is_dir():
        raise ValueError(f"cwd does not exist: {value}")
    return candidate


def _kill_tree(proc: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
        )
    else:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)  # type: ignore[attr-defined]
    with suppress(ProcessLookupError):
        proc.kill()


def execute(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout_s: float,
) -> Execution:
    """Execute ``argv`` and capture at most the tail of each output stream."""
    started = time.perf_counter()
    if os.name == "nt":
        proc = subprocess.Popen(
            list(argv),
            cwd=str(cwd),
            env=dict(env),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    else:
        proc = subprocess.Popen(
            list(argv),
            cwd=str(cwd),
            env=dict(env),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )

    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc)
        stdout, stderr = proc.communicate()
    duration_ms = int((time.perf_counter() - started) * 1000)
    return Execution(
        exit_code=None if timed_out else proc.returncode,
        stdout=truncate_tail(decode_output(stdout)),
        stderr=truncate_tail(decode_output(stderr)),
        duration_ms=duration_ms,
        timed_out=timed_out,
    )
