import pytest

from docexec.assertions.builtin import evaluate, evaluate_exists
from docexec.models import BlockResult, Directive, DocBlock
from docexec.runner.executor import Execution


def make_block(*pairs: tuple[str, str]) -> DocBlock:
    return DocBlock(
        file="README.md",
        line=10,
        lang="bash",
        code="",
        code_start_line=11,
        directives=[
            Directive(name=name, value=value, line=2 + index)
            for index, (name, value) in enumerate(pairs)
        ],
    )


def run(
    block: DocBlock,
    *,
    stdout: str = "",
    stderr: str = "",
    exit_code: int = 0,
    timed_out: bool = False,
) -> BlockResult:
    execution = Execution(
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        duration_ms=5,
        timed_out=timed_out,
    )
    return evaluate(block, execution, timeout_s=60)


@pytest.mark.parametrize(
    ("directives", "exit_code", "expected"),
    [
        ((), 0, "pass"),
        ((), 1, "fail"),
        ((("assert-exit", "2"),), 2, "pass"),
        ((("assert-exit", "2"),), 0, "fail"),
        ((("assert-exit", "255"),), 255, "pass"),
        ((("assert-exit", "1"),), 1, "pass"),
    ],
)
def test_assert_exit(
    directives: tuple[tuple[str, str], ...], exit_code: int, expected: str
) -> None:
    assert run(make_block(*directives), exit_code=exit_code).status == expected


@pytest.mark.parametrize(
    ("value", "stdout", "expected"),
    [
        ("Usage:", "Usage: tool", "pass"),
        ("foo", "foo foo", "pass"),
        ("missing", "abc", "fail"),
        ("Usage:", "usage:", "fail"),
        ("x", "", "fail"),
        ("你好", "你好，世界", "pass"),
    ],
)
def test_stdout_contains(value: str, stdout: str, expected: str) -> None:
    result = run(make_block(("stdout-contains", value)), stdout=stdout)
    assert result.status == expected


@pytest.mark.parametrize(
    ("pattern", "stdout", "expected"),
    [
        ("^Usage:", "Usage: tool\n", "pass"),
        ("^beta", "alpha\nbeta\n", "pass"),
        (r"v\d+\.\d+", "release v1.2", "pass"),
        ("nope", "abc", "fail"),
        ("(?i)error", "ERROR", "pass"),
    ],
)
def test_stdout_regex(pattern: str, stdout: str, expected: str) -> None:
    result = run(make_block(("stdout-regex", pattern)), stdout=stdout)
    assert result.status == expected


@pytest.mark.parametrize(
    ("value", "stdout", "expected"),
    [
        ("error", "ok", "pass"),
        ("error", "an error", "fail"),
        ("secret", "public", "pass"),
        ("失败", "执行失败", "fail"),
        ("deprecated", "", "pass"),
    ],
)
def test_stdout_not_contains(value: str, stdout: str, expected: str) -> None:
    result = run(make_block(("stdout-not-contains", value)), stdout=stdout)
    assert result.status == expected


@pytest.mark.parametrize(
    ("value", "stderr", "expected"),
    [
        ("warning", "warning: x", "pass"),
        ("warning", "", "fail"),
        ("warning", "different", "fail"),
        ("错误", "发生错误", "pass"),
        ("line 2", "line 1\nline 2", "pass"),
    ],
)
def test_stderr_contains(value: str, stderr: str, expected: str) -> None:
    result = run(make_block(("stderr-contains", value)), stderr=stderr)
    assert result.status == expected


def test_timeout_is_an_error() -> None:
    result = run(make_block(), timed_out=True)

    assert result.status == "error"
    assert result.exit_code is None
    assert "timed out after 60s" in result.failures[0]


def test_multiple_failures_are_collected() -> None:
    block = make_block(("stdout-contains", "Usage:"), ("stderr-contains", "warn"))
    result = run(block, stdout="", stderr="", exit_code=1)

    assert result.status == "fail"
    assert len(result.failures) == 3


def test_pass_keeps_output_and_exit_code() -> None:
    result = run(make_block(("stdout-contains", "ok")), stdout="ok\n", exit_code=0)

    assert result.status == "pass"
    assert result.stdout == "ok\n"
    assert result.exit_code == 0
    assert result.failures == []


def test_check_exists_passes(monkeypatch) -> None:
    monkeypatch.setattr(
        "docexec.assertions.builtin.shutil.which",
        lambda command, path=None: f"/usr/bin/{command}",
    )

    result = evaluate_exists(make_block(("check-exists", "tool")), {"PATH": "/bin"})

    assert result.status == "pass"
    assert result.failures == []


def test_check_exists_fails_for_missing_command(monkeypatch) -> None:
    monkeypatch.setattr("docexec.assertions.builtin.shutil.which", lambda command, path=None: None)

    result = evaluate_exists(make_block(("check-exists", "missing")), {"PATH": "/bin"})

    assert result.status == "fail"
    assert "command 'missing' not found on PATH" in result.failures


def test_check_exists_supports_multiple_commands(monkeypatch) -> None:
    monkeypatch.setattr(
        "docexec.assertions.builtin.shutil.which",
        lambda command, path=None: f"/usr/bin/{command}",
    )

    result = evaluate_exists(
        make_block(("check-exists", "one"), ("check-exists", "two")),
        {"PATH": "/bin"},
    )

    assert result.status == "pass"


def test_check_exists_reports_partial_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        "docexec.assertions.builtin.shutil.which",
        lambda command, path=None: "/usr/bin/one" if command == "one" else None,
    )

    result = evaluate_exists(
        make_block(("check-exists", "one"), ("check-exists", "two")),
        {"PATH": "/bin"},
    )

    assert result.status == "fail"
    assert result.failures == ["command 'two' not found on PATH"]


def test_check_exists_uses_env_path(monkeypatch) -> None:
    seen: dict[str, str | None] = {}

    def fake_which(command: str, path: str | None = None) -> str:
        seen["command"] = command
        seen["path"] = path
        return "/usr/bin/tool"

    monkeypatch.setattr("docexec.assertions.builtin.shutil.which", fake_which)

    evaluate_exists(make_block(("check-exists", "tool")), {"PATH": "/custom/bin"})

    assert seen == {"command": "tool", "path": "/custom/bin"}


def test_check_exists_does_not_fall_back_to_host_path(monkeypatch) -> None:
    def unexpected_which(command: str, path: str | None = None) -> str:
        raise AssertionError("shutil.which must not be called without an environment PATH")

    monkeypatch.setattr("docexec.assertions.builtin.shutil.which", unexpected_which)

    result = evaluate_exists(make_block(("check-exists", "python")), {})

    assert result.status == "fail"
    assert result.failures == ["command 'python' not found on PATH"]


def test_check_exists_reads_path_case_insensitively(monkeypatch) -> None:
    seen: dict[str, str | None] = {}

    def fake_which(command: str, path: str | None = None) -> str:
        seen["command"] = command
        seen["path"] = path
        return "/usr/bin/tool"

    monkeypatch.setattr("docexec.assertions.builtin.shutil.which", fake_which)

    evaluate_exists(make_block(("check-exists", "tool")), {"Path": "/custom/bin"})

    assert seen == {"command": "tool", "path": "/custom/bin"}
