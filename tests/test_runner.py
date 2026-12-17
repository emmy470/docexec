import os
from pathlib import Path

import pytest

from docexec.models import Directive, DocBlock
from docexec.runner.env import build_env
from docexec.runner.executor import execute
from docexec.runner.pipeline import run_block
from docexec.runner.shell import build_command

ROOT = Path(__file__).resolve().parents[1]
BASE_ENV = dict(os.environ)


def _bash_status() -> tuple[bool, str]:
    argv, reason = build_command("bash", "printf ok")
    if argv is None:
        return False, reason
    probe = execute(argv, cwd=ROOT, env=build_env(base=os.environ), timeout_s=5)
    if probe.exit_code == 0 and probe.stdout == "ok":
        return True, ""
    return False, "bash is not usable in this environment"


_BASH_OK, _BASH_REASON = _bash_status()
requires_bash = pytest.mark.skipif(not _BASH_OK, reason=_BASH_REASON)
requires_cmd = pytest.mark.skipif(os.name != "nt", reason="cmd.exe is Windows-only")


def make_block(
    code: str,
    *,
    lang: str = "bash",
    directives: tuple[tuple[str, str], ...] = (),
) -> DocBlock:
    return DocBlock(
        file="README.md",
        line=1,
        lang=lang,
        code=code,
        code_start_line=2,
        directives=[
            Directive(name=name, value=value, line=2 + index)
            for index, (name, value) in enumerate(directives)
        ],
    )


@requires_bash
def test_run_block_passes() -> None:
    block = make_block("printf 'hello\\n'", directives=(("stdout-contains", "hello"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.stdout == "hello\n"


@requires_bash
def test_run_block_fails_on_exit_code() -> None:
    result = run_block(make_block("exit 3"), root=ROOT, base_env=BASE_ENV)

    assert result.status == "fail"
    assert result.exit_code == 3
    assert "expected exit code 0, got 3" in result.failures


@requires_bash
def test_run_block_timeout_is_an_error() -> None:
    block = make_block("sleep 5", directives=(("timeout", "1"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "error"
    assert result.message == "timeout"


def test_skip_directive_avoids_execution() -> None:
    block = make_block(
        "exit 1",
        directives=(("skip", ""), ("skip-reason", "needs a real cluster")),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "skip"
    assert result.message == "needs a real cluster"


def test_missing_required_env_is_skipped() -> None:
    env = {key: value for key, value in BASE_ENV.items() if key != "TOKEN"}
    block = make_block("printf '%s' \"$TOKEN\"", directives=(("require-env", "TOKEN"),))

    result = run_block(block, root=ROOT, base_env=env)

    assert result.status == "skip"
    assert "missing environment: TOKEN" in result.message


@requires_bash
def test_required_env_is_passed_through() -> None:
    env = dict(BASE_ENV, TOKEN="abc123")
    block = make_block(
        "printf '%s' \"$TOKEN\"",
        directives=(("require-env", "TOKEN"), ("stdout-contains", "abc123")),
    )

    result = run_block(block, root=ROOT, base_env=env)

    assert result.status == "pass"
    assert result.stdout == "abc123"


@requires_bash
def test_secret_is_not_leaked_to_child() -> None:
    env = dict(BASE_ENV, DOEXEC_SECRET="top-secret")
    block = make_block(
        "printf '%s' \"${DOEXEC_SECRET:-missing}\"",
        directives=(("stdout-contains", "missing"),),
    )

    result = run_block(block, root=ROOT, base_env=env)

    assert result.status == "pass"
    assert result.stdout == "missing"


@requires_bash
def test_no_proxy_is_set_by_default() -> None:
    block = make_block(
        "printf '%s' \"${NO_PROXY:-unset}\"",
        directives=(("stdout-contains", "*"),),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.stdout == "*"


@requires_bash
def test_allow_network_does_not_set_no_proxy() -> None:
    block = make_block(
        "printf '%s' \"${NO_PROXY:-unset}\"",
        directives=(("allow-network", ""), ("stdout-contains", "unset")),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"


def test_check_exists_does_not_execute(monkeypatch) -> None:
    monkeypatch.setattr(
        "docexec.assertions.builtin.shutil.which",
        lambda command, path=None: "/usr/bin/python",
    )
    block = make_block("exit 1", directives=(("check-exists", "python"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.exit_code is None


def test_unsupported_language_is_skipped() -> None:
    result = run_block(make_block("puts 1", lang="ruby"), root=ROOT, base_env=BASE_ENV)

    assert result.status == "skip"
    assert "unsupported language" in result.message


def test_python_block_runs_with_a_python_interpreter() -> None:
    block = make_block(
        "import sys\nprint(sys.version_info.major)\n",
        lang="python",
        directives=(("stdout-contains", "3"),),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.stdout.strip() == "3"


def test_python_block_keeps_unicode_output() -> None:
    block = make_block(
        "print('中文输出')\n",
        lang="python",
        directives=(("stdout-contains", "中文输出"),),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.stdout == "中文输出\n"


def test_python_block_requests_utf8_stdio() -> None:
    block = make_block(
        "import os\nprint(os.environ.get('PYTHONIOENCODING'))\n",
        lang="python",
        directives=(("stdout-contains", "utf-8"),),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert result.stdout == "utf-8\n"


def test_cwd_outside_root_is_an_error() -> None:
    block = make_block("pwd", directives=(("cwd", ".."),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "error"
    assert "inside the repository root" in result.message


@requires_bash
def test_cwd_inside_root_is_used() -> None:
    block = make_block("pwd", directives=(("cwd", "tests/fixtures"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert "tests/fixtures" in result.stdout


@requires_cmd
def test_cmd_block_passes() -> None:
    block = make_block("echo hello", lang="cmd", directives=(("stdout-contains", "hello"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"


@requires_cmd
def test_cmd_block_reports_exit_code() -> None:
    result = run_block(make_block("exit /b 3", lang="cmd"), root=ROOT, base_env=BASE_ENV)

    assert result.status == "fail"
    assert result.exit_code == 3


@requires_cmd
def test_cmd_required_env_is_passed_through() -> None:
    env = dict(BASE_ENV, TOKEN="abc123")
    block = make_block(
        "echo %TOKEN%",
        lang="cmd",
        directives=(("require-env", "TOKEN"), ("stdout-contains", "abc123")),
    )

    result = run_block(block, root=ROOT, base_env=env)

    assert result.status == "pass"


@requires_cmd
def test_cmd_no_proxy_is_set_by_default() -> None:
    block = make_block("echo %NO_PROXY%", lang="cmd", directives=(("stdout-contains", "*"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"


@requires_cmd
def test_cmd_timeout_is_an_error() -> None:
    block = make_block(
        "ping -n 6 127.0.0.1 >nul",
        lang="cmd",
        directives=(("timeout", "1"),),
    )

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "error"
    assert result.message == "timeout"


@requires_cmd
def test_cmd_cwd_inside_root_is_used() -> None:
    block = make_block("cd", lang="cmd", directives=(("cwd", "tests/fixtures"),))

    result = run_block(block, root=ROOT, base_env=BASE_ENV)

    assert result.status == "pass"
    assert "fixtures" in result.stdout
