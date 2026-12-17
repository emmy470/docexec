"""Evaluate a block's directives against its process outcome."""

from __future__ import annotations

import re
import shutil
from collections.abc import Mapping

from docexec.models import BlockResult, DocBlock, Status
from docexec.runner.executor import Execution


def skipped(block: DocBlock, reason: str) -> BlockResult:
    """Build a skip result with a human-readable reason."""
    return BlockResult(
        file=block.file,
        line=block.line,
        status="skip",
        exit_code=None,
        duration_ms=0,
        message=reason,
    )


def evaluate_exists(block: DocBlock, env: Mapping[str, str]) -> BlockResult:
    """Check ``check-exists`` commands without running the block."""
    failures: list[str] = []
    path = env.get("PATH")
    if path is None:
        path = next((value for key, value in env.items() if key.upper() == "PATH"), None)
    for directive in block.get_all("check-exists"):
        if path is None or shutil.which(directive.value, path=path) is None:
            failures.append(f"command '{directive.value}' not found on PATH")
    status: Status = "fail" if failures else "pass"
    return BlockResult(
        file=block.file,
        line=block.line,
        status=status,
        exit_code=None,
        duration_ms=0,
        failures=failures,
    )


def evaluate(block: DocBlock, execution: Execution, *, timeout_s: float) -> BlockResult:
    """Apply exit code and output assertions to an execution."""
    if execution.timed_out:
        return BlockResult(
            file=block.file,
            line=block.line,
            status="error",
            exit_code=None,
            duration_ms=execution.duration_ms,
            stdout=execution.stdout,
            stderr=execution.stderr,
            failures=[f"timed out after {timeout_s:g}s"],
            message="timeout",
        )

    failures: list[str] = []
    assert_exit = block.first("assert-exit")
    expected = int(assert_exit.value) if assert_exit is not None else 0
    if execution.exit_code != expected:
        failures.append(f"expected exit code {expected}, got {execution.exit_code}")

    for directive in block.get_all("stdout-contains"):
        if directive.value not in execution.stdout:
            failures.append(f"stdout does not contain {directive.value!r}")
    for directive in block.get_all("stdout-regex"):
        if re.search(directive.value, execution.stdout, re.MULTILINE) is None:
            failures.append(f"stdout does not match regex {directive.value!r}")
    for directive in block.get_all("stdout-not-contains"):
        if directive.value in execution.stdout:
            failures.append(f"stdout contains forbidden text {directive.value!r}")
    for directive in block.get_all("stderr-contains"):
        if directive.value not in execution.stderr:
            failures.append(f"stderr does not contain {directive.value!r}")

    status: Status = "fail" if failures else "pass"
    return BlockResult(
        file=block.file,
        line=block.line,
        status=status,
        exit_code=execution.exit_code,
        duration_ms=execution.duration_ms,
        stdout=execution.stdout,
        stderr=execution.stderr,
        failures=failures,
    )
