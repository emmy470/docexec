from pathlib import Path

from typer.testing import CliRunner

from docexec.cli import app

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


def test_action_metadata_is_composite() -> None:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")

    assert "using: composite" in text
    assert "paths:" in text
    assert "leave empty to use config" in text
    assert "config:" in text
    assert "comment:" in text
    assert "fail_on:" in text
    assert "GITHUB_STEP_SUMMARY" in text


def test_action_self_test_workflow_uses_local_action() -> None:
    text = (ROOT / ".github" / "workflows" / "action-self-test.yml").read_text(encoding="utf-8")

    assert "uses: ./" in text
    assert "examples/cli-tool/README.md" in text
    assert "expected_failure.outcome" in text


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
