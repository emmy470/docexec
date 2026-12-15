"""Markdown report suitable for a pull-request comment."""

from __future__ import annotations

import re

from docexec.models import Report, ReportItem
from docexec.report import tail_lines


def _fence(code: str) -> str:
    longest = max((len(match) for match in re.findall(r"`+", code)), default=0)
    return "`" * max(3, longest + 1)


def _render_failure(item: ReportItem) -> list[str]:
    result = item.result
    fence = _fence(item.block.code)
    lines = [
        f"### ❌ {result.file}:{result.line}",
        f"{fence}{item.block.lang}",
        item.block.code.rstrip("\n"),
        fence,
    ]
    for failure in result.failures:
        lines.append(f"- {failure}")
    output = result.stdout or result.stderr
    tail = tail_lines(output, 20)
    if tail:
        lines.extend(["", "```text", tail, "```"])
    return lines


def render_markdown(report: Report) -> str:
    """Render the PR comment described in the project plan."""
    counts = report.counts()
    lines = [
        "## docexec — 文档命令可执行性",
        "",
        f"✅ {counts['pass']} blocks passed　❌ {counts['fail']} failed　"
        f"⏭️ {counts['skip']} skipped　⏱️ {report.duration_ms / 1000:.1f}s",
    ]
    failures = [item for item in report.items if item.result.status in {"fail", "error"}]
    for item in failures:
        lines.append("")
        lines.extend(_render_failure(item))

    skipped = [item for item in report.items if item.result.status == "skip"]
    if skipped:
        lines.extend(["", "### 跳过的块", ""])
        for item in skipped:
            lines.append(f"- `{item.result.file}:{item.result.line}` — {item.result.message}")

    if failures:
        lines.extend(
            [
                "",
                '> 修复后重跑，或用 `# docexec: skip-reason "说明"` 豁免。',
            ]
        )
    return "\n".join(lines) + "\n"
