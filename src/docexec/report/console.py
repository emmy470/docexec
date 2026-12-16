"""Human-readable terminal report."""

from __future__ import annotations

from rich.console import Console

from docexec.models import Report, ReportItem
from docexec.report import tail_lines

_COLORS = {"fail": "red", "skip": "yellow", "error": "magenta"}


def _print_item(item: ReportItem, console: Console) -> None:
    result = item.result
    color = _COLORS[result.status]
    console.print(
        f"[{color}]{result.status.upper()}[/{color}] "
        f"{result.file}:{result.line} ({item.block.lang or '-'})"
    )
    if result.message:
        console.print(f"  {result.message}")
    for failure in result.failures:
        console.print(f"  - {failure}")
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
        f"跳过 {counts['skip']} · 错误 {counts['error']} · "
        f"{report.duration_ms / 1000:.1f}s"
    )
    for item in report.items:
        if item.result.status != "pass":
            console.print()
            _print_item(item, console)
    if not report.has_failures():
        console.print("[green]OK: 所有文档命令通过或跳过[/green]")
