"""Human-readable terminal report."""

from __future__ import annotations

from rich.console import Console
from rich.markup import escape

from docexec.models import Report, ReportItem
from docexec.report import tail_lines

_COLORS = {"fail": "red", "skip": "yellow", "error": "magenta", "baselined": "cyan"}


def _print_item(item: ReportItem, console: Console) -> None:
    result = item.result
    color = _COLORS[result.status]
    console.print(
        f"[{color}]{result.status.upper()}[/{color}] "
        f"{escape(result.file)}:{result.line} ({escape(item.block.lang or '-')})"
    )
    if result.message:
        console.print(f"  {result.message}", markup=False)
    if result.baseline is not None:
        console.print(f"  baseline: {result.baseline.reason}", markup=False)
    for failure in result.failures:
        console.print(f"  - {failure}", markup=False)
    for label, output in (("stdout", result.stdout), ("stderr", result.stderr)):
        tail = tail_lines(output, 12)
        if tail:
            console.print(f"[dim]{label}:[/dim]")
            console.print(tail, markup=False, style="dim")


def print_report(report: Report, console: Console) -> None:
    """Print a compact summary followed by every non-passing block."""
    counts = report.counts()
    console.print(
        f"[bold]docexec[/bold] — 通过 {counts['pass']} · 失败 {counts['fail']} · "
        f"跳过 {counts['skip']} · 错误 {counts['error']} · 基线 {counts['baselined']} · "
        f"忽略 {len(report.ignored_paths)} · "
        f"{report.duration_ms / 1000:.1f}s"
    )
    for item in report.items:
        if item.result.status != "pass":
            console.print()
            _print_item(item, console)
    if report.baseline.stale:
        console.print()
        console.print("[red]过期基线条目:[/red]")
        for entry in report.baseline.stale:
            console.print(
                f"  - {entry.file} ({entry.lang or '-'}) "
                f"{entry.fingerprint[:19]}… #{entry.occurrence}: {entry.reason}",
                markup=False,
            )
    if report.ignored_paths:
        console.print()
        console.print("[dim]忽略路径:[/dim]")
        for ignored in report.ignored_paths:
            console.print(
                f"  - {ignored.path} ({ignored.kind}; {ignored.pattern})",
                markup=False,
            )
    if not report.has_failures():
        console.print("[green]OK: 所有文档命令通过、命中基线或跳过[/green]")
