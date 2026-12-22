import subprocess
from pathlib import Path

import scripts.github_action as github_action
import yaml
from scripts.github_action import (
    COMMENT_MARKER,
    GitHubApiError,
    _comment_text,
    _diagnostic_report,
    _summary_text,
    check_environment,
    run_action,
    split_paths,
)
from typer.testing import CliRunner

from docexec.cli import app

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


def test_action_metadata_is_composite() -> None:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    runner_text = (ROOT / "scripts" / "github_action.py").read_text(encoding="utf-8")
    payload = yaml.safe_load(text)

    assert "using: composite" in text
    assert "paths:" in text
    assert "leave empty to use config" in text
    assert "config:" in text
    assert "comment:" in text
    assert "fail_on:" in text
    assert "GITHUB_STEP_SUMMARY" in runner_text
    assert '"scripts", "github_action.py"' in text
    assert "shell: bash" not in text
    assert payload["runs"]["using"] == "composite"
    assert "report_path" in payload["outputs"]
    run_steps = [step for step in payload["runs"]["steps"] if "run" in step]
    assert run_steps
    assert all(step["shell"] == "python" for step in run_steps)


def test_action_self_test_workflow_uses_local_action_and_cross_platform_matrix() -> None:
    text = (ROOT / ".github" / "workflows" / "action-self-test.yml").read_text(encoding="utf-8")
    payload = yaml.load(text, Loader=yaml.BaseLoader)

    assert "uses: ./" in text
    assert "examples/python-native/README.md" in text
    assert "examples/rst-guide/guide.rst" in text
    assert "expected_failure.outcome" in text
    assert "ubuntu-latest" in text
    assert "windows-latest" in text
    assert "macos-latest" in text
    assert "pull-requests" not in payload["permissions"]
    assert "pull-requests: write" in text


def test_action_path_input_is_trimmed() -> None:
    assert split_paths(" README.md, docs ,, guide.rst ") == ["README.md", "docs", "guide.rst"]


def test_action_does_not_forward_the_comment_token_to_docexec() -> None:
    child = check_environment(
        {
            "PATH": "/bin",
            "GITHUB_TOKEN": "secret",
            "github_token": "secret-lowercase",
            "GITHUB_ENV": "/tmp/github-env",
            "GITHUB_OUTPUT": "/tmp/github-output",
            "GITHUB_PATH": "/tmp/github-path",
            "GITHUB_STEP_SUMMARY": "/tmp/github-summary",
            "GITHUB_SHA": "abc123",
            "DOEXEC_FAIL_ON": "fail",
        }
    )

    assert child == {"PATH": "/bin", "GITHUB_SHA": "abc123", "DOEXEC_FAIL_ON": "fail"}


def test_action_writes_summary_outputs_and_report(tmp_path: Path) -> None:
    summary = tmp_path / "summary.md"
    output = tmp_path / "output.txt"
    commands: list[list[str]] = []

    def check(command: list[str]) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="# report\n\npass\n", stderr="")

    code = run_action(
        {
            "DOEXEC_PATHS": " README.md, docs ",
            "DOEXEC_CONFIG": "docexec.toml",
            "DOEXEC_FAIL_ON": "fail",
            "DOEXEC_COMMENT": "false",
            "GITHUB_EVENT_NAME": "push",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_STEP_SUMMARY": str(summary),
            "GITHUB_OUTPUT": str(output),
        },
        check_runner=check,
    )

    assert code == 0
    assert commands[0][-8:] == [
        "README.md",
        "docs",
        "--config",
        "docexec.toml",
        "--format",
        "markdown",
        "--fail-on",
        "fail",
    ]
    assert (tmp_path / "docexec-report.md").read_text(encoding="utf-8") == "# report\n\npass\n"
    assert "# report" in summary.read_text(encoding="utf-8")
    outputs = output.read_text(encoding="utf-8")
    assert "exit_code=0" in outputs
    assert f"report_path={tmp_path / 'docexec-report.md'}" in outputs


def test_action_comment_failure_does_not_mask_check_failure(tmp_path: Path, capsys) -> None:
    def check(command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, stdout="# report\n\nfail\n", stderr="")

    def fail_comment(report: str, env) -> None:
        del report, env
        raise GitHubApiError("comments are read-only")

    code = run_action(
        {
            "DOEXEC_PATHS": "README.md",
            "DOEXEC_FAIL_ON": "fail",
            "DOEXEC_COMMENT": "true",
            "DOEXEC_PR_NUMBER": "12",
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_TOKEN": "redacted",
            "GITHUB_REPOSITORY": "emmy470/docexec",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(tmp_path / "output.txt"),
        },
        check_runner=check,
        comment_publisher=fail_comment,
    )

    assert code == 1
    assert "could not publish the pull-request comment" in capsys.readouterr().err
    assert "exit_code=1" in (tmp_path / "output.txt").read_text(encoding="utf-8")


def test_action_comment_has_a_stable_marker_and_limit() -> None:
    text = _comment_text("# report\n")

    assert text.startswith(COMMENT_MARKER)
    assert len(_comment_text("x" * 100_000)) <= 60_000


def test_action_summary_has_a_limit() -> None:
    text = _summary_text("x" * 1_000_000)

    assert len(text) <= 900_000
    assert "report_path" in text


def test_action_summary_limit_is_byte_bounded_for_multibyte_text() -> None:
    text = _summary_text("中文" * 400_000)

    assert len(text.encode("utf-8")) <= 900_000
    assert "report_path" in text


def test_action_diagnostic_report_fences_embedded_backticks() -> None:
    report = _diagnostic_report(2, "parser failed after ````text\n")

    assert "`````text\nparser failed after ````text\n`````" in report
    assert "\n```text\nparser failed" not in report


def test_action_updates_an_existing_marker_comment(monkeypatch) -> None:
    calls: list[tuple[str, str, dict[str, object] | None]] = []

    monkeypatch.setattr(github_action, "_find_comment", lambda *args, **kwargs: 42)

    def api(
        method: str, endpoint: str, *, token: str, body: dict[str, object] | None = None
    ) -> None:
        del token
        calls.append((method, endpoint, body))

    monkeypatch.setattr(github_action, "_api_request", api)
    github_action.publish_pull_request_comment(
        "# report\n",
        {
            "GITHUB_TOKEN": "redacted",
            "GITHUB_REPOSITORY": "emmy470/docexec",
            "DOEXEC_PR_NUMBER": "7",
        },
    )

    assert calls == [
        (
            "PATCH",
            "/repos/emmy470/docexec/issues/comments/42",
            {"body": f"{COMMENT_MARKER}\n# report\n"},
        )
    ]


def test_action_creates_a_comment_when_no_marker_exists(monkeypatch) -> None:
    calls: list[str] = []

    monkeypatch.setattr(github_action, "_find_comment", lambda *args, **kwargs: None)

    def api(
        method: str, endpoint: str, *, token: str, body: dict[str, object] | None = None
    ) -> None:
        del token, body
        calls.append(f"{method} {endpoint}")

    monkeypatch.setattr(github_action, "_api_request", api)
    github_action.publish_pull_request_comment(
        "# report\n",
        {
            "GITHUB_TOKEN": "redacted",
            "GITHUB_REPOSITORY": "emmy470/docexec",
            "DOEXEC_PR_NUMBER": "7",
        },
    )

    assert calls == ["POST /repos/emmy470/docexec/issues/7/comments"]


def test_passing_examples_pass(monkeypatch) -> None:
    monkeypatch.chdir(ROOT)

    result = runner.invoke(
        app,
        [
            "check",
            "examples/cli-tool/README.md",
            "examples/python-lib/README.md",
            "examples/python-native/README.md",
        ],
    )

    assert result.exit_code == 0


def test_broken_example_is_caught(monkeypatch) -> None:
    monkeypatch.chdir(ROOT)

    result = runner.invoke(app, ["check", "examples/ops-docs/README.md"])

    assert result.exit_code == 1
    assert "not found on PATH" in result.output
