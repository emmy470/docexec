import json
from pathlib import Path

from typer.testing import CliRunner

from docexec import __version__
from docexec.cli import app
from docexec.models import BlockResult, DocBlock

runner = CliRunner()
CLI_ROOT = Path(__file__).parent / "fixtures" / "cli"


def pass_result(block: DocBlock) -> BlockResult:
    return BlockResult(
        file=block.file,
        line=block.line,
        status="pass",
        exit_code=0,
        duration_ms=1,
        stdout="ok\n",
    )


def fail_result(block: DocBlock) -> BlockResult:
    return BlockResult(
        file=block.file,
        line=block.line,
        status="fail",
        exit_code=1,
        duration_ms=1,
        failures=["expected exit code 0, got 1"],
    )


def test_help_lists_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("baseline", "check", "init", "links", "list"):
        assert command in result.output


def test_version_flag() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_check_passes(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: pass_result(block))

    result = runner.invoke(app, ["check", "README.md"])

    assert result.exit_code == 0
    assert "通过 3" in result.output


def test_check_fails_with_exit_code_one(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: fail_result(block))

    result = runner.invoke(app, ["check", "README.md"])

    assert result.exit_code == 1
    assert "失败 3" in result.output


def test_check_fail_on_never_returns_zero(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: fail_result(block))

    result = runner.invoke(app, ["check", "README.md", "--fail-on", "never"])

    assert result.exit_code == 0


def test_check_defaults_to_readme(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: pass_result(block))

    result = runner.invoke(app, ["check"])

    assert result.exit_code == 0
    assert "通过 3" in result.output


def test_check_json_format(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: pass_result(block))

    result = runner.invoke(app, ["check", "README.md", "--format", "json"])

    payload = json.loads(result.output)
    assert result.exit_code == 0
    assert payload["summary"]["pass"] == 3
    assert len(payload["blocks"]) == 3
    assert payload["blocks"][1]["directives"][0]["name"] == "assert-exit"


def test_check_reports_ignored_paths_instead_of_hiding_them(tmp_path, monkeypatch) -> None:
    (tmp_path / "docs" / "generated").mkdir(parents=True)
    (tmp_path / "README.md").write_text("# Readme\n\n```bash\necho ok\n```\n", encoding="utf-8")
    (tmp_path / "docs" / "generated" / "old.md").write_text(
        "# Old\n\n```bash\nexit 1\n```\n", encoding="utf-8"
    )
    (tmp_path / "docexec.toml").write_text(
        'version = 2\npaths = ["README.md", "docs"]\nignore = ["docs/generated/**"]\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: pass_result(block))

    result = runner.invoke(app, ["check", "--format", "json"])
    payload = json.loads(result.output)

    assert result.exit_code == 0
    assert payload["summary"]["ignored_paths"] == 1
    assert payload["ignored_paths"] == [
        {
            "path": "docs/generated",
            "kind": "directory",
            "pattern": "docs/generated/**",
        }
    ]

    text = runner.invoke(app, ["check"])
    assert text.exit_code == 0
    assert "忽略 1" in text.output
    assert "docs/generated" in text.output

    listed = runner.invoke(app, ["list"])
    assert listed.exit_code == 0
    assert "忽略路径: 1" in listed.output


def test_check_markdown_format(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    monkeypatch.setattr("docexec.cli.run_block", lambda block, **kwargs: fail_result(block))

    result = runner.invoke(app, ["check", "README.md", "--format", "markdown"])

    assert result.exit_code == 1
    assert "## docexec — 文档命令可执行性" in result.output
    assert "README.md:3" in result.output


def test_check_rejects_invalid_format(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "README.md", "--format", "xml"])

    assert result.exit_code == 2
    assert "unsupported format" in result.output


def test_check_rejects_invalid_jobs(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "README.md", "--jobs", "0"])

    assert result.exit_code == 2
    assert "jobs must be greater than 0" in result.output


def test_check_jobs_processes_all_blocks(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    seen: list[int] = []

    def fake_run(block: DocBlock, **kwargs: object) -> BlockResult:
        seen.append(block.line)
        return pass_result(block)

    monkeypatch.setattr("docexec.cli.run_block", fake_run)

    result = runner.invoke(app, ["check", "README.md", "--jobs", "2"])

    assert result.exit_code == 0
    assert sorted(seen) == [3, 8, 12]


def test_check_parse_error_exits_two(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "bad.md"])

    assert result.exit_code == 2
    assert "bad.md:1: unknown directive 'nope'" in result.output


def test_check_missing_path_exits_two(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "missing.md"])

    assert result.exit_code == 2
    assert "path does not exist" in result.output


def test_check_unmatched_glob_exits_two(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "docs/*.md"])

    assert result.exit_code == 2
    assert "glob pattern matched no files" in result.output


def test_list_prints_blocks_and_directives(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["list", "README.md"])

    assert result.exit_code == 0
    assert "README.md:3" in result.output
    assert "assert-exit" in result.output


def test_init_prints_suggestions_without_editing(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)
    path = CLI_ROOT / "README.md"
    before = path.read_text(encoding="utf-8")

    result = runner.invoke(app, ["init", "README.md"])

    assert result.exit_code == 0
    assert "README.md:3" in result.output
    assert "assert-exit 0" in result.output
    assert "skip-reason" in result.output
    assert path.read_text(encoding="utf-8") == before


def test_check_skip_block_end_to_end(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "skip.md"])

    assert result.exit_code == 0
    assert "跳过 1" in result.output


def test_check_failure_exit_one_end_to_end(monkeypatch) -> None:
    monkeypatch.chdir(CLI_ROOT)

    result = runner.invoke(app, ["check", "fail.md"])

    assert result.exit_code == 1
    assert "失败 1" in result.output
    assert "not found on PATH" in result.output


def test_list_renders_bracketed_code_without_markup_errors(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text(
        "# Title\n\n```bash\nif [ -f x ]; then echo '[/]'; fi\n```\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["list", "README.md"])

    assert result.exit_code == 0
    assert "[/]" in result.output


def test_check_console_failure_prints_bracketed_message(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text(
        '<!-- docexec: stdout-contains "[/]" -->\n```python\nprint("ok")\n```\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["check", "README.md"])

    assert result.exit_code == 1
    assert "[/]" in result.output
