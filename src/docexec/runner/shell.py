"""Choose an interpreter for a fenced code block."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

_BASH_LANGS = {"bash", "sh", "shell", "console"}
_POWERSHELL_LANGS = {"powershell", "pwsh"}
_CMD_LANGS = {"cmd", "bat"}
_PYTHON_LANGS = {"python"}
SUPPORTED_LANGS = frozenset(_BASH_LANGS | _POWERSHELL_LANGS | _CMD_LANGS | _PYTHON_LANGS)


def _find_bash() -> str | None:
    found = shutil.which("bash")
    if found is not None:
        return found
    git = shutil.which("git")
    if git is None:
        return None
    root = Path(git).resolve().parent.parent
    for relative in ("bin/bash.exe", "usr/bin/bash.exe"):
        candidate = root / relative
        if candidate.is_file():
            return str(candidate)
    return None


def _find_powershell() -> str | None:
    for name in ("pwsh", "powershell"):
        found = shutil.which(name)
        if found is not None:
            return found
    return None


def _find_cmd() -> str | None:
    if os.name == "nt":
        comspec = os.environ.get("COMSPEC")
        if comspec and Path(comspec).is_file():
            return comspec
    return shutil.which("cmd")


def _find_python(executable: str | None = None) -> str | None:
    if executable:
        candidate = Path(executable).expanduser()
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(executable)
        if found is not None:
            return found
        return None
    if not getattr(sys, "frozen", False) and Path(sys.executable).is_file():
        return sys.executable
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found is not None:
            return found
    return None


def build_command(
    lang: str, code: str, *, python_executable: str | None = None
) -> tuple[list[str] | None, str]:
    """Return the argv for a block, or None plus the reason it is skipped."""
    normalized = lang.lower()
    if normalized in _BASH_LANGS:
        bash = _find_bash()
        if bash is None:
            return None, "bash is not available on this system"
        return [bash, "-euo", "pipefail", "-c", code], ""
    if normalized in _POWERSHELL_LANGS:
        powershell = _find_powershell()
        if powershell is None:
            return None, "powershell is not available on this system"
        return [powershell, "-NoProfile", "-NonInteractive", "-Command", code], ""
    if normalized in _CMD_LANGS:
        cmd = _find_cmd()
        if cmd is None:
            return None, "cmd.exe is not available on this system"
        return [cmd, "/d", "/s", "/c", code], ""
    if normalized in _PYTHON_LANGS:
        python = _find_python(python_executable)
        if python is None:
            return None, f"Python interpreter is not available: {python_executable or 'python'}"
        return [python, "-c", code], ""
    if not normalized:
        return None, "missing language tag"
    return None, f"unsupported language '{lang}'"
