"""Orchestrate environment setup, shell selection, execution, and assertions."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from docexec.assertions.builtin import evaluate, evaluate_exists, skipped
from docexec.config import DEFAULT_TIMEOUT_S
from docexec.models import BlockResult, DocBlock
from docexec.runner.env import build_env, missing_env
from docexec.runner.executor import execute, resolve_cwd
from docexec.runner.shell import build_command

__all__ = ["DEFAULT_TIMEOUT_S", "run_block"]


def _require_envs(block: DocBlock) -> list[str]:
    names: list[str] = []
    for directive in block.get_all("require-env"):
        names.extend(part.strip() for part in directive.value.split(",") if part.strip())
    return names


def _timeout(block: DocBlock, default_timeout_s: int) -> int:
    directive = block.first("timeout")
    return int(directive.value) if directive is not None else default_timeout_s


def _error_result(block: DocBlock, message: str) -> BlockResult:
    return BlockResult(
        file=block.file,
        line=block.line,
        status="error",
        exit_code=None,
        duration_ms=0,
        message=message,
    )


def run_block(
    block: DocBlock,
    *,
    root: Path,
    base_env: Mapping[str, str] | None = None,
    default_timeout_s: int = DEFAULT_TIMEOUT_S,
    python_executable: str | None = None,
) -> BlockResult:
    """Execute one block and apply its assertions."""
    if block.first("skip") is not None:
        skip_reason = block.first("skip-reason")
        message = skip_reason.value if skip_reason is not None else "skipped by directive"
        return skipped(block, message)

    source = dict(os.environ if base_env is None else base_env)
    required = _require_envs(block)
    missing = missing_env(required, source)
    if missing:
        return skipped(block, f"missing environment: {', '.join(missing)}")

    env = build_env(
        require=required,
        allow_network=block.first("allow-network") is not None,
        base=source,
    )
    if block.lang.lower() == "python":
        env.setdefault("PYTHONIOENCODING", "utf-8")
    if block.get_all("check-exists"):
        return evaluate_exists(block, env)

    argv, unavailable = build_command(block.lang, block.code, python_executable=python_executable)
    if argv is None:
        return skipped(block, unavailable)

    cwd_directive = block.first("cwd")
    try:
        cwd = resolve_cwd(root, cwd_directive.value if cwd_directive is not None else None)
    except ValueError as exc:
        return _error_result(block, str(exc))

    timeout_s = _timeout(block, default_timeout_s)
    execution = execute(argv, cwd=cwd, env=env, timeout_s=timeout_s)
    return evaluate(block, execution, timeout_s=timeout_s)
