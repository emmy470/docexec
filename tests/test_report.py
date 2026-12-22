import json
from io import StringIO

from rich.console import Console

from docexec.models import (
    BaselineEntry,
    BaselineMatch,
    BaselineReport,
    BlockResult,
    DocBlock,
    IgnoredPath,
    Report,
    ReportItem,
)
from docexec.report import tail_lines
from docexec.report.console import print_report
from docexec.report.json import render_json
from docexec.report.markdown import render_markdown


def make_report() -> Report:
    passed = DocBlock(file="README.md", line=3, lang="bash", code="echo ok\n", code_start_line=4)
    failed = DocBlock(
        file="README.md",
        line=8,
        lang="bash",
        code="mytool --hlep\n",
        code_start_line=9,
    )
    return Report(
        items=[
            ReportItem(
                block=passed,
                result=BlockResult(
                    file="README.md",
                    line=3,
                    status="pass",
                    exit_code=0,
                    duration_ms=10,
                    stdout="ok\n",
                ),
            ),
            ReportItem(
                block=failed,
                result=BlockResult(
                    file="README.md",
                    line=8,
                    status="fail",
                    exit_code=1,
                    duration_ms=20,
                    stderr="mytool: error: unrecognized arguments: --hlep\n",
                    failures=["expected exit code 0, got 1"],
                ),
            ),
        ],
        duration_ms=30,
    )


def make_error_report() -> Report:
    block = DocBlock(
        file="README.md",
        line=12,
        lang="bash",
        code="pwd\n",
        code_start_line=13,
    )
    return Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file="README.md",
                    line=12,
                    status="error",
                    exit_code=None,
                    duration_ms=5,
                    stdout="before\n",
                    stderr="fatal: cannot enter cwd\n",
                    message="cwd does not exist: missing-dir",
                ),
            )
        ],
        duration_ms=5,
    )


def test_json_report_contains_summary_and_blocks() -> None:
    payload = json.loads(render_json(make_report()))

    assert payload["schema_version"] == 2
    assert payload["summary"] == {
        "pass": 1,
        "fail": 1,
        "skip": 0,
        "error": 0,
        "duration_ms": 30,
        "baselined": 0,
        "ignored_paths": 0,
        "stale_baseline": 0,
    }
    assert payload["baseline"] == {
        "path": None,
        "loaded": False,
        "entries": 0,
        "matched": 0,
        "stale": [],
    }
    assert payload["ignored_paths"] == []
    assert payload["blocks"][0]["code_start_line"] == 4
    assert payload["blocks"][0]["baseline"] is None
    assert payload["blocks"][1]["status"] == "fail"
    assert payload["blocks"][1]["failures"] == ["expected exit code 0, got 1"]


def make_baseline_report() -> Report:
    block = DocBlock(
        file="README.md",
        line=5,
        lang="bash",
        code="legacy --flag\n",
        code_start_line=6,
    )
    fingerprint = "sha256:" + "a" * 64
    stale_entry = BaselineEntry(
        file="README.md",
        lang="bash",
        fingerprint="sha256:" + "b" * 64,
        occurrence=1,
        reason="was accepted last release",
    )
    return Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file="README.md",
                    line=5,
                    status="baselined",
                    exit_code=1,
                    duration_ms=3,
                    failures=["expected exit code 0, got 1"],
                    baseline=BaselineMatch(fingerprint=fingerprint, reason="tracked upstream"),
                ),
            )
        ],
        duration_ms=3,
        ignored_paths=[
            IgnoredPath(path="docs/generated", kind="directory", pattern="docs/generated/**")
        ],
        baseline=BaselineReport(
            path="docexec-baseline.json",
            loaded=True,
            entries=2,
            stale=[stale_entry],
        ),
    )


def test_json_report_exposes_baseline_and_ignored_paths() -> None:
    payload = json.loads(render_json(make_baseline_report()))

    assert payload["summary"]["baselined"] == 1
    assert payload["summary"]["ignored_paths"] == 1
    assert payload["summary"]["stale_baseline"] == 1
    assert payload["baseline"]["path"] == "docexec-baseline.json"
    assert payload["baseline"]["loaded"] is True
    assert payload["baseline"]["matched"] == 1
    assert payload["baseline"]["stale"][0]["reason"] == "was accepted last release"
    assert payload["ignored_paths"] == [
        {"path": "docs/generated", "kind": "directory", "pattern": "docs/generated/**"}
    ]
    assert payload["blocks"][0]["status"] == "baselined"
    assert payload["blocks"][0]["baseline"] == {
        "fingerprint": "sha256:" + "a" * 64,
        "reason": "tracked upstream",
    }


def test_baseline_report_is_not_silent_in_markdown_and_console() -> None:
    report = make_baseline_report()
    markdown = render_markdown(report)
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=140)
    print_report(report, console)
    text = buffer.getvalue()

    assert "🧾 1 baselined" in markdown
    assert "🚫 1 ignored" in markdown
    assert "### 🧾 基线命中的块" in markdown
    assert "tracked upstream" in markdown
    assert "### ⚠️ 过期基线条目" in markdown
    assert "was accepted last release" in markdown
    assert "### 🚫 忽略的路径" in markdown
    assert "docs/generated" in markdown
    assert "基线 1" in text
    assert "忽略 1" in text
    assert "BASELINED" in text
    assert "tracked upstream" in text
    assert "过期基线条目" in text
    assert "docs/generated" in text
    assert "OK:" not in text


def test_report_keeps_all_v1_required_fields() -> None:
    payload = json.loads(render_json(make_report()))

    assert {"pass", "fail", "skip", "error", "duration_ms"} <= set(payload["summary"])
    for block in payload["blocks"]:
        assert {
            "file",
            "line",
            "code_start_line",
            "lang",
            "code",
            "directives",
            "status",
            "exit_code",
            "duration_ms",
            "stdout",
            "stderr",
            "failures",
            "message",
        } <= set(block)


def test_markdown_report_contains_failure_details() -> None:
    text = render_markdown(make_report())

    assert text.startswith("## docexec")
    assert "✅ 1 blocks passed" in text
    assert "### ❌ README.md:8" in text
    assert "```bash" in text
    assert "mytool --hlep" in text
    assert "mytool: error" in text


def test_markdown_report_sizes_output_fences_around_backticks() -> None:
    block = DocBlock(
        file="README.md",
        line=1,
        lang="bash",
        code="printf 'ok\\n'\n",
        code_start_line=2,
    )
    report = Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file="README.md",
                    line=1,
                    status="fail",
                    exit_code=1,
                    duration_ms=2,
                    stdout="before\n````text\nafter\n",
                    failures=["expected exit code 0, got 1"],
                ),
            )
        ],
        duration_ms=2,
    )

    text = render_markdown(report)

    assert "`````text\nstdout:\nbefore\n````text\nafter\n`````" in text
    assert "\n```text\nstdout:" not in text


def test_console_report_shows_non_passing_blocks() -> None:
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=120)

    print_report(make_report(), console)

    text = buffer.getvalue()
    assert "通过 1" in text
    assert "失败 1" in text
    assert "README.md:8" in text
    assert "expected exit code 0, got 1" in text


def test_error_report_shows_message_and_both_streams() -> None:
    markdown = render_markdown(make_error_report())
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=120)

    print_report(make_error_report(), console)
    text = buffer.getvalue()

    assert "cwd does not exist: missing-dir" in markdown
    assert "stdout:\nbefore" in markdown
    assert "stderr:\nfatal: cannot enter cwd" in markdown
    assert "⚠️ 1 errors" in markdown
    assert "stdout:" in text
    assert "stderr:" in text
    assert "before" in text
    assert "fatal: cannot enter cwd" in text
    assert "cwd does not exist: missing-dir" in text


def test_tail_lines_keeps_the_end() -> None:
    text = "\n".join(f"line {index}" for index in range(30))

    tail = tail_lines(text, 5)

    assert tail.splitlines() == ["line 25", "line 26", "line 27", "line 28", "line 29"]


def test_console_report_prints_bracketed_text_literally() -> None:
    block = DocBlock(
        file="docs/[draft].md",
        line=4,
        lang="bash",
        code="echo x\n",
        code_start_line=5,
    )
    report = Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file=block.file,
                    line=block.line,
                    status="fail",
                    exit_code=1,
                    duration_ms=2,
                    failures=["stdout does not contain '[/]'"],
                ),
            )
        ],
        duration_ms=2,
        ignored_paths=[IgnoredPath(path="docs/[old].md", kind="file", pattern="docs/[old].md")],
        baseline=BaselineReport(
            path="baseline.json",
            loaded=True,
            entries=1,
            stale=[
                BaselineEntry(
                    file="docs/[old].md",
                    lang="bash",
                    fingerprint="sha256:" + "a" * 64,
                    occurrence=1,
                    reason="see [/] note",
                )
            ],
        ),
    )
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=200)

    print_report(report, console)

    text = buffer.getvalue()
    assert "[/]" in text
    assert "docs/[draft].md" in text
    assert "docs/[old].md" in text
    assert "see [/] note" in text
