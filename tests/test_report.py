import json
from io import StringIO

from rich.console import Console

from docexec.models import BlockResult, DocBlock, Report, ReportItem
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

    assert payload["schema_version"] == 1
    assert payload["summary"] == {
        "pass": 1,
        "fail": 1,
        "skip": 0,
        "error": 0,
        "duration_ms": 30,
    }
    assert payload["blocks"][0]["code_start_line"] == 4
    assert payload["blocks"][1]["status"] == "fail"
    assert payload["blocks"][1]["failures"] == ["expected exit code 0, got 1"]


def test_markdown_report_contains_failure_details() -> None:
    text = render_markdown(make_report())

    assert text.startswith("## docexec")
    assert "✅ 1 blocks passed" in text
    assert "### ❌ README.md:8" in text
    assert "```bash" in text
    assert "mytool --hlep" in text
    assert "mytool: error" in text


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
