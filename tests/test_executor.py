import os
import sys
from pathlib import Path

import pytest

from docexec.runner.env import build_env
from docexec.runner.executor import execute, resolve_cwd, truncate_tail

ROOT = Path(__file__).resolve().parents[1]
ENV = build_env(base=os.environ)


def test_execute_captures_output_and_exit_code() -> None:
    execution = execute(
        [
            sys.executable,
            "-c",
            "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)",
        ],
        cwd=ROOT,
        env=ENV,
        timeout_s=10,
    )

    assert execution.exit_code == 3
    assert execution.stdout == "out\n"
    assert execution.stderr == "err\n"
    assert execution.timed_out is False


def test_execute_kills_timed_out_process() -> None:
    execution = execute(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        cwd=ROOT,
        env=ENV,
        timeout_s=0.2,
    )

    assert execution.timed_out is True
    assert execution.exit_code is None
    assert execution.duration_ms < 4000


def test_execute_uses_requested_cwd() -> None:
    execution = execute(
        [sys.executable, "-c", "import os; print(os.getcwd())"],
        cwd=ROOT / "tests" / "fixtures",
        env=ENV,
        timeout_s=10,
    )

    assert Path(execution.stdout.strip()).name == "fixtures"


def test_truncate_tail_keeps_the_end() -> None:
    text = "HEAD" + "x" * 100_000 + "TAIL"
    trimmed = truncate_tail(text, limit=1024)

    assert "TAIL" in trimmed
    assert not trimmed.startswith("HEAD")
    assert "truncated" in trimmed
    assert len(trimmed.encode("utf-8")) < 1024 + 80


def test_truncate_tail_leaves_short_output_alone() -> None:
    assert truncate_tail("hello", limit=1024) == "hello"


def test_resolve_cwd_defaults_to_root() -> None:
    assert resolve_cwd(ROOT, None) == ROOT.resolve()


def test_resolve_cwd_accepts_nested_directory() -> None:
    assert resolve_cwd(ROOT, "tests/fixtures") == (ROOT / "tests" / "fixtures").resolve()


def test_resolve_cwd_rejects_escape() -> None:
    with pytest.raises(ValueError, match="inside the repository root"):
        resolve_cwd(ROOT, "..")


def test_resolve_cwd_rejects_missing_directory() -> None:
    with pytest.raises(ValueError, match="does not exist"):
        resolve_cwd(ROOT, "missing-dir")
