"""Command-line interface for docexec."""

from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from docexec import __version__
from docexec import baseline as baseline_io
from docexec.baseline import BaselineError
from docexec.config import Config, ConfigError, load_config
from docexec.links import LinkResult, check_documents, render_links_json
from docexec.models import (
    BaselineEntry,
    BaselineReport,
    BlockResult,
    DocBlock,
    IgnoredPath,
    Report,
    ReportItem,
)
from docexec.parser import parse_document
from docexec.parser.directives import DirectiveError
from docexec.parser.filters import discover_documents_audited
from docexec.report.console import print_report
from docexec.report.json import render_json
from docexec.report.markdown import render_markdown
from docexec.runner.pipeline import run_block
from docexec.runner.shell import SUPPORTED_LANGS

FORMATS = {"text", "json", "markdown"}
LINK_FORMATS = {"text", "json"}
FAIL_ON = {"fail", "never"}

app = typer.Typer(
    name="docexec",
    help="Run the commands in your documentation as real tests.",
    no_args_is_help=True,
    add_completion=False,
)


def _show_version(value: bool) -> None:
    if value:
        typer.echo(f"docexec {__version__}")
        raise typer.Exit()


@app.callback()
def _root(
    version: bool = typer.Option(
        False,
        "--version",
        help="Show the installed version and exit.",
        callback=_show_version,
        is_eager=True,
    ),
) -> None:
    """Validate the commands that live in README and docs."""


def _selected_paths(paths: list[str] | None, config: Config) -> list[str]:
    return list(paths) if paths else list(config.paths)


def _load_blocks_audited(
    paths: list[str], root: Path, config: Config
) -> tuple[list[DocBlock], list[IgnoredPath]]:
    blocks: list[DocBlock] = []
    discovery = discover_documents_audited(paths, root=root, ignore=config.ignore)
    for document in discovery.documents:
        blocks.extend(parse_document(document, root=root))
    return blocks, discovery.ignored


def _load_config(config_path: str | None, root: Path) -> Config:
    return load_config(Path(config_path) if config_path else None, root=root)


def _fail(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(2)


def _echo_ignored(ignored: list[IgnoredPath]) -> None:
    if not ignored:
        return
    typer.echo(f"忽略路径: {len(ignored)}")
    for item in ignored:
        typer.echo(f"  - {item.path} ({item.kind}; {item.pattern})")


def _run_blocks(
    blocks: list[DocBlock],
    *,
    root: Path,
    config: Config,
    python_executable: str | None,
    jobs: int,
) -> tuple[list[BlockResult], int]:
    started = time.perf_counter()
    selected_python = python_executable or config.defaults.python or None

    def run(block: DocBlock) -> BlockResult:
        return run_block(
            block,
            root=root,
            default_timeout_s=config.defaults.timeout,
            python_executable=selected_python,
        )

    if jobs == 1:
        results = [run(block) for block in blocks]
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(run, blocks))
    duration_ms = int((time.perf_counter() - started) * 1000)
    return results, duration_ms


def _print_links_report(
    results: list[LinkResult],
    *,
    ignored_paths: list[IgnoredPath],
    duration_ms: int,
) -> None:
    counts = {"ok": 0, "fail": 0, "skip": 0}
    for result in results:
        counts[result.status] += 1
    console = Console()
    console.print(
        f"[bold]docexec links[/bold] — 正常 {counts['ok']} · 失败 {counts['fail']} · "
        f"跳过 {counts['skip']} · 忽略 {len(ignored_paths)} · {duration_ms / 1000:.1f}s"
    )
    for result in results:
        if result.status == "ok":
            continue
        color = "red" if result.status == "fail" else "yellow"
        console.print(f"[{color}]{result.status.upper()}[/{color}]", end=" ")
        console.print(
            f"{result.file}:{result.line} -> {result.target}",
            markup=False,
        )
        if result.message:
            console.print(f"  {result.message}", markup=False)
    if ignored_paths:
        console.print("[dim]忽略路径:[/dim]")
        for ignored in ignored_paths:
            console.print(
                f"  - {ignored.path} ({ignored.kind}; {ignored.pattern})",
                markup=False,
            )
    if counts["fail"] == 0:
        console.print("[green]OK: 所有已启用检查的链接通过[/green]")


@app.command()
def check(
    paths: list[str] | None = typer.Argument(None, help="Files, directories, or glob patterns."),
    config_path: str | None = typer.Option(
        None, "--config", help="Path to docexec.toml; defaults to the repository root."
    ),
    output_format: str = typer.Option("text", "--format", help="text, json, or markdown."),
    jobs: int = typer.Option(1, "--jobs", "-j", help="Number of parallel workers."),
    fail_on: str = typer.Option("fail", "--fail-on", help="fail or never."),
    python_executable: str | None = typer.Option(
        None, "--python", help="Python interpreter for native python blocks."
    ),
    baseline_path: str | None = typer.Option(
        None, "--baseline", help="Explicit baseline file path inside the repository."
    ),
    no_baseline: bool = typer.Option(
        False, "--no-baseline", help="Ignore a baseline configured in docexec.toml."
    ),
) -> None:
    """Extract documented commands, run them, and assert the results."""
    if output_format not in FORMATS:
        _fail(f"unsupported format: {output_format}")
    if fail_on not in FAIL_ON:
        _fail(f"unsupported fail-on value: {fail_on}")
    if jobs < 1:
        _fail("jobs must be greater than 0")
    if baseline_path is not None and no_baseline:
        _fail("--baseline and --no-baseline cannot be used together")

    root = Path.cwd()
    baseline_entries: list[BaselineEntry] = []
    baseline_report = BaselineReport()
    try:
        config = _load_config(config_path, root)
        blocks, ignored_paths = _load_blocks_audited(_selected_paths(paths, config), root, config)
        selected_baseline = None if no_baseline else (baseline_path or config.baseline)
        if selected_baseline is not None:
            resolved_baseline, baseline_entries = baseline_io.load_baseline(selected_baseline, root)
            baseline_report = BaselineReport(
                path=resolved_baseline.relative_to(root.resolve()).as_posix(),
                loaded=True,
                entries=len(baseline_entries),
            )
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

    results, duration_ms = _run_blocks(
        blocks,
        root=root,
        config=config,
        python_executable=python_executable,
        jobs=jobs,
    )
    if baseline_report.loaded:
        baseline_report.stale = baseline_io.apply_baseline(blocks, results, baseline_entries)

    report = Report(
        items=[
            ReportItem(block=block, result=result)
            for block, result in zip(blocks, results, strict=True)
        ],
        duration_ms=duration_ms,
        ignored_paths=ignored_paths,
        baseline=baseline_report,
    )
    if output_format == "json":
        typer.echo(render_json(report))
    elif output_format == "markdown":
        typer.echo(render_markdown(report))
    else:
        print_report(report, Console())

    if fail_on == "never" or not report.has_failures():
        return
    raise typer.Exit(1)


@app.command("baseline")
def create_baseline(
    paths: list[str] | None = typer.Argument(None, help="Files, directories, or glob patterns."),
    config_path: str | None = typer.Option(
        None, "--config", help="Path to docexec.toml; defaults to the repository root."
    ),
    output: str | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Baseline output path; defaults to config baseline or docexec-baseline.json.",
    ),
    reason: str = typer.Option(
        ..., "--reason", help="Non-empty reason recorded for every captured failure."
    ),
    jobs: int = typer.Option(1, "--jobs", "-j", help="Number of parallel workers."),
    python_executable: str | None = typer.Option(
        None, "--python", help="Python interpreter for native python blocks."
    ),
) -> None:
    """Create or replace a baseline from current assertion failures."""
    if jobs < 1:
        _fail("jobs must be greater than 0")
    if not reason.strip():
        _fail("--reason must not be blank")

    root = Path.cwd()
    try:
        config = _load_config(config_path, root)
        blocks, ignored_paths = _load_blocks_audited(_selected_paths(paths, config), root, config)
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

    results, _duration_ms = _run_blocks(
        blocks,
        root=root,
        config=config,
        python_executable=python_executable,
        jobs=jobs,
    )
    errors = [
        (block, result)
        for block, result in zip(blocks, results, strict=True)
        if result.status == "error"
    ]
    if errors:
        for block, result in errors:
            typer.echo(
                f"{block.file}:{block.line}: {result.message or 'execution error'}",
                err=True,
            )
        typer.echo(
            "baseline was not written because execution errors are not accepted by baselines",
            err=True,
        )
        raise typer.Exit(1)

    try:
        entries = baseline_io.build_baseline_entries(blocks, results, reason=reason)
        selected_output = output or config.baseline or baseline_io.DEFAULT_BASELINE_NAME
        written = baseline_io.write_baseline(selected_output, entries, root=root)
    except (BaselineError, ValueError) as exc:
        _fail(str(exc))
    relative_output = written.relative_to(root.resolve()).as_posix()
    typer.echo(f"已写入基线 {relative_output}: {len(entries)} 个失败块")
    _echo_ignored(ignored_paths)


@app.command()
def links(
    paths: list[str] | None = typer.Argument(None, help="Files, directories, or glob patterns."),
    config_path: str | None = typer.Option(
        None, "--config", help="Path to docexec.toml; defaults to the repository root."
    ),
    output_format: str = typer.Option("text", "--format", help="text or json."),
    online: bool = typer.Option(
        False, "--online", help="Check http(s) targets; remote links are skipped by default."
    ),
    timeout_s: float = typer.Option(10.0, "--timeout", help="Remote request timeout in seconds."),
    jobs: int = typer.Option(4, "--jobs", "-j", help="Number of remote checks in parallel."),
    allow_private_network: bool = typer.Option(
        False,
        "--allow-private-network",
        help="Allow remote checks to resolve to private, loopback, or link-local addresses.",
    ),
) -> None:
    """Check local and optional remote documentation links."""
    if output_format not in LINK_FORMATS:
        _fail(f"unsupported format: {output_format}")
    if jobs < 1:
        _fail("jobs must be greater than 0")
    if timeout_s <= 0:
        _fail("timeout must be greater than 0")

    root = Path.cwd()
    try:
        config = _load_config(config_path, root)
        discovery = discover_documents_audited(
            _selected_paths(paths, config),
            root=root,
            ignore=config.ignore,
        )
        results, duration_ms = check_documents(
            discovery.documents,
            root=root,
            online=online,
            timeout_s=timeout_s,
            allow_private_network=allow_private_network,
            jobs=jobs,
        )
    except (ConfigError, OSError, UnicodeError, ValueError) as exc:
        _fail(str(exc))

    if output_format == "json":
        typer.echo(
            render_links_json(
                results,
                duration_ms=duration_ms,
                ignored_paths=discovery.ignored,
            )
        )
    else:
        _print_links_report(
            results,
            ignored_paths=discovery.ignored,
            duration_ms=duration_ms,
        )
    if any(result.status == "fail" for result in results):
        raise typer.Exit(1)


@app.command("list")
def list_blocks(
    paths: list[str] | None = typer.Argument(None, help="Files, directories, or glob patterns."),
    config_path: str | None = typer.Option(
        None, "--config", help="Path to docexec.toml; defaults to the repository root."
    ),
) -> None:
    """List documented command blocks and their parsed directives."""
    root = Path.cwd()
    try:
        config = _load_config(config_path, root)
        blocks, ignored_paths = _load_blocks_audited(_selected_paths(paths, config), root, config)
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

    console = Console()
    table = Table(title="docexec blocks")
    table.add_column("位置", no_wrap=True)
    table.add_column("语言", no_wrap=True)
    table.add_column("指令")
    table.add_column("首行")
    for block in blocks:
        directives = ", ".join(directive.name for directive in block.directives) or "-"
        first_line = next((line.strip() for line in block.code.splitlines() if line.strip()), "")
        table.add_row(
            Text(f"{block.file}:{block.line}"),
            Text(block.lang or "-"),
            Text(directives),
            Text(first_line[:60]),
        )
    console.print(table)
    _echo_ignored(ignored_paths)


@app.command()
def init(
    paths: list[str] | None = typer.Argument(None, help="Files, directories, or glob patterns."),
    config_path: str | None = typer.Option(
        None, "--config", help="Path to docexec.toml; defaults to the repository root."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Only print suggestions."),
) -> None:
    """Suggest annotations for documented commands without editing files."""
    del dry_run
    root = Path.cwd()
    try:
        config = _load_config(config_path, root)
        blocks, ignored_paths = _load_blocks_audited(_selected_paths(paths, config), root, config)
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

    suggestions = 0
    for block in blocks:
        if block.directives:
            continue
        suggestions += 1
        first_line = next((line.strip() for line in block.code.splitlines() if line.strip()), "")
        typer.echo(f"{block.file}:{block.line} ({block.lang or '-'})")
        if first_line:
            typer.echo(f"  {first_line}")
        if block.lang in SUPPORTED_LANGS:
            typer.echo("  # docexec: assert-exit 0")
        else:
            typer.echo("  # docexec: skip")
            typer.echo('  # docexec: skip-reason "not an executable command block"')
        typer.echo()

    if suggestions == 0:
        typer.echo("没有需要补充注解的代码块。")
    _echo_ignored(ignored_paths)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with suppress(OSError, ValueError):
                reconfigure(encoding="utf-8", errors="replace")
    app()


if __name__ == "__main__":
    main()
