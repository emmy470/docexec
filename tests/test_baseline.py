import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docexec.baseline import (
    BaselineError,
    apply_baseline,
    build_baseline_entries,
    failure_fingerprint,
    load_baseline,
    write_baseline,
)
from docexec.cli import app
from docexec.models import BaselineEntry, BlockResult, DocBlock

runner = CliRunner()


def make_block(
    code: str,
    *,
    line: int = 1,
    lang: str = "bash",
    directive: tuple[str, str] | None = None,
) -> DocBlock:
    from docexec.models import Directive

    directives = (
        [Directive(name=directive[0], value=directive[1], line=line + 1)]
        if directive is not None
        else []
    )
    return DocBlock(
        file="README.md",
        line=line,
        lang=lang,
        code=code,
        code_start_line=line + 1,
        directives=directives,
    )


def fail_result(block: DocBlock, *, exit_code: int = 1) -> BlockResult:
    return BlockResult(
        file=block.file,
        line=block.line,
        status="fail",
        exit_code=exit_code,
        duration_ms=1,
        failures=[f"expected exit code 0, got {exit_code}"],
    )


def test_fingerprint_ignores_source_lines_but_tracks_code_and_failure() -> None:
    first = make_block("mytool --old\n", line=3)
    shifted = make_block("mytool --old\n", line=30)

    assert failure_fingerprint(first, fail_result(first)) == failure_fingerprint(
        shifted, fail_result(shifted)
    )

    changed_code = make_block("mytool --new\n", line=3)
    changed_failure = make_block("mytool --old\n", line=3)
    assert failure_fingerprint(first, fail_result(first)) != failure_fingerprint(
        changed_code, fail_result(changed_code)
    )
    assert failure_fingerprint(first, fail_result(first, exit_code=2)) != failure_fingerprint(
        changed_failure, fail_result(changed_failure)
    )


def test_baseline_matches_one_occurrence_and_does_not_suppress_errors() -> None:
    first = make_block("mytool --old\n", line=3)
    second = make_block("mytool --old\n", line=8)
    blocks = [first, second]
    initial_results = [fail_result(first), fail_result(second)]
    entries = build_baseline_entries(blocks, initial_results, reason="tracked upstream")

    assert len(entries) == 2
    assert [entry.occurrence for entry in entries] == [1, 2]

    results = [fail_result(first), fail_result(second)]
    stale = apply_baseline(blocks, results, entries[:1])

    assert results[0].status == "baselined"
    assert results[0].baseline is not None
    assert results[0].baseline.reason == "tracked upstream"
    assert results[1].status == "fail"
    assert stale == []

    error = BlockResult(
        file=first.file,
        line=first.line,
        status="error",
        exit_code=None,
        duration_ms=1,
        message="timeout",
    )
    error_stale = apply_baseline([first], [error], entries[:1])

    assert error.status == "error"
    assert error_stale == entries[:1]


def test_baseline_round_trip_is_deterministic_and_validated(tmp_path: Path) -> None:
    block = make_block("mytool --old\n")
    entries = build_baseline_entries([block], [fail_result(block)], reason="known failure")
    written = write_baseline("quality/baseline.json", entries, root=tmp_path)

    path, loaded = load_baseline("quality/baseline.json", tmp_path)
    assert written == path
    assert loaded == entries
    text = written.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert json.loads(text)["version"] == 1

    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps(
            {
                "version": 1,
                "entries": [
                    {
                        "file": "../outside.md",
                        "lang": "bash",
                        "fingerprint": "sha256:" + "a" * 64,
                        "occurrence": 1,
                        "reason": "bad path",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(BaselineError, match="repository root"):
        load_baseline("bad.json", tmp_path)

    bad.write_text('{"version": 2, "entries": []}', encoding="utf-8")
    with pytest.raises(BaselineError, match="version must be 1"):
        load_baseline("bad.json", tmp_path)


def test_cli_baseline_command_then_check_and_stale_entry(tmp_path: Path, monkeypatch) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(
        "# Readme\n\n```bash\nfail-one\n```\n\n```bash\npass-one\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "docexec.toml").write_text(
        'version = 2\npaths = ["README.md"]\nbaseline = "docexec-baseline.json"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    def fake_run(block: DocBlock, **kwargs: object) -> BlockResult:
        del kwargs
        if "fail" in block.code:
            return fail_result(block)
        return BlockResult(
            file=block.file,
            line=block.line,
            status="pass",
            exit_code=0,
            duration_ms=1,
        )

    monkeypatch.setattr("docexec.cli.run_block", fake_run)

    created = runner.invoke(app, ["baseline", "--reason", "tracked upstream"])
    assert created.exit_code == 0
    assert "docexec-baseline.json" in created.output
    baseline = json.loads((tmp_path / "docexec-baseline.json").read_text(encoding="utf-8"))
    assert len(baseline["entries"]) == 1
    assert baseline["entries"][0]["reason"] == "tracked upstream"

    checked = runner.invoke(app, ["check", "--format", "json"])
    payload = json.loads(checked.output)
    assert checked.exit_code == 0
    assert payload["schema_version"] == 2
    assert payload["summary"]["fail"] == 0
    assert payload["summary"]["baselined"] == 1
    assert payload["summary"]["stale_baseline"] == 0
    assert payload["baseline"]["loaded"] is True
    assert payload["baseline"]["matched"] == 1
    assert [block["status"] for block in payload["blocks"]] == ["baselined", "pass"]

    readme.write_text(
        "# Readme\n\n```bash\nfail-two\n```\n\n```bash\npass-one\n```\n",
        encoding="utf-8",
    )
    stale = runner.invoke(app, ["check", "--format", "json"])
    stale_payload = json.loads(stale.output)
    assert stale.exit_code == 1
    assert stale_payload["summary"]["fail"] == 1
    assert stale_payload["summary"]["stale_baseline"] == 1
    assert stale_payload["baseline"]["stale"][0]["reason"] == "tracked upstream"

    bypassed = runner.invoke(app, ["check", "--no-baseline", "--format", "json"])
    bypassed_payload = json.loads(bypassed.output)
    assert bypassed.exit_code == 1
    assert bypassed_payload["baseline"]["loaded"] is False
    assert bypassed_payload["summary"]["baselined"] == 0

    nonfatal = runner.invoke(app, ["check", "--fail-on", "never"])
    assert nonfatal.exit_code == 0


def test_cli_baseline_refuses_execution_errors(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text("# Readme\n\n```bash\nslow\n```\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    def fake_run(block: DocBlock, **kwargs: object) -> BlockResult:
        del kwargs
        return BlockResult(
            file=block.file,
            line=block.line,
            status="error",
            exit_code=None,
            duration_ms=1,
            message="timeout",
        )

    monkeypatch.setattr("docexec.cli.run_block", fake_run)

    result = runner.invoke(app, ["baseline", "--reason", "should not hide errors"])

    assert result.exit_code == 1
    assert "execution errors are not accepted" in result.output
    assert not (tmp_path / "docexec-baseline.json").exists()


def test_cli_rejects_invalid_or_escaping_baseline(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text("# Readme\n", encoding="utf-8")
    (tmp_path / "docexec.toml").write_text(
        'version = 2\nbaseline = "docexec-baseline.json"\n', encoding="utf-8"
    )
    (tmp_path / "docexec-baseline.json").write_text(
        '{"version": 2, "entries": []}', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    invalid = runner.invoke(app, ["check"])
    assert invalid.exit_code == 2
    assert "baseline version must be 1" in invalid.output

    outside = runner.invoke(
        app,
        ["baseline", "--reason", "test", "--output", "../outside.json"],
    )
    assert outside.exit_code == 2
    assert "inside the repository root" in outside.output


def test_write_baseline_rejects_unloadable_entries(tmp_path: Path) -> None:
    block = make_block("mytool --old\n")
    valid = build_baseline_entries([block], [fail_result(block)], reason="known")
    invalid = BaselineEntry(
        file="../outside.md",
        lang=valid[0].lang,
        fingerprint=valid[0].fingerprint,
        occurrence=1,
        reason="bad path",
    )

    with pytest.raises(BaselineError, match="repository root"):
        write_baseline("bad.json", [invalid], root=tmp_path)

    assert not (tmp_path / "bad.json").exists()


def test_write_baseline_rejects_duplicate_entries(tmp_path: Path) -> None:
    block = make_block("mytool --old\n")
    entries = build_baseline_entries([block], [fail_result(block)], reason="known")

    with pytest.raises(BaselineError, match="duplicate"):
        write_baseline("bad.json", [*entries, *entries], root=tmp_path)

    assert not (tmp_path / "bad.json").exists()


def test_baseline_capture_rejects_documents_outside_repository_relative_paths(
    tmp_path: Path,
) -> None:
    block = DocBlock(
        file="/outside/README.md",
        line=1,
        lang="bash",
        code="mytool --old\n",
        code_start_line=2,
    )

    with pytest.raises(BaselineError, match="repository root"):
        build_baseline_entries([block], [fail_result(block)], reason="known")


def test_write_baseline_does_not_collide_with_fixed_tmp_name(tmp_path: Path) -> None:
    (tmp_path / "docexec-baseline.json.tmp").mkdir()
    block = make_block("mytool --old\n")
    entries = build_baseline_entries([block], [fail_result(block)], reason="known")

    written = write_baseline("docexec-baseline.json", entries, root=tmp_path)

    assert written.is_file()
    assert json.loads(written.read_text(encoding="utf-8"))["entries"] == [
        {
            "file": "README.md",
            "lang": "bash",
            "fingerprint": entries[0].fingerprint,
            "occurrence": 1,
            "reason": "known",
        }
    ]
    assert not list(tmp_path.glob(".*.tmp"))
