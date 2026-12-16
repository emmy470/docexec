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

from docexec import __version__
from docexec.config import Config, ConfigError, load_config
from docexec.models import BlockResult, DocBlock, Report, ReportItem
from docexec.parser import parse_document
from docexec.parser.directives import DirectiveError
from docexec.parser.filters import discover_documents
from docexec.report.console import print_report
from docexec.report.json import render_json
from docexec.report.markdown import render_markdown
from docexec.runner.pipeline import run_block
from docexec.runner.shell import SUPPORTED_LANGS

FORMATS = {"text", "json", "markdown"}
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


def _load_blocks(paths: list[str], root: Path, config: Config) -> list[DocBlock]:
    blocks: list[DocBlock] = []
    for document in discover_documents(paths, root=root, ignore=config.ignore):
        blocks.extend(parse_document(document, root=root))
    return blocks


def _load_config(config_path: str | None, root: Path) -> Config:
    return load_config(Path(config_path) if config_path else None, root=root)


def _fail(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(2)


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
) -> None:
    """Extract documented commands, run them, and assert the results."""
    if output_format not in FORMATS:
        _fail(f"unsupported format: {output_format}")
    if fail_on not in FAIL_ON:
        _fail(f"unsupported fail-on value: {fail_on}")
    if jobs < 1:
        _fail("jobs must be greater than 0")

    root = Path.cwd()
    try:
        config = _load_config(config_path, root)
        blocks = _load_blocks(_selected_paths(paths, config), root, config)
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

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

    report = Report(
        items=[
            ReportItem(block=block, result=result)
            for block, result in zip(blocks, results, strict=True)
        ],
        duration_ms=duration_ms,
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
        blocks = _load_blocks(_selected_paths(paths, config), root, config)
    except (ConfigError, DirectiveError, OSError, ValueError) as exc:
        _fail(str(exc))

    table = Table(title="docexec blocks")
    table.add_column("位置", no_wrap=True)
    table.add_column("语言", no_wrap=True)
    table.add_column("指令")
    table.add_column("首行")
    for block in blocks:
        directives = ", ".join(directive.name for directive in block.directives) or "-"
        first_line = next((line.strip() for line in block.code.splitlines() if line.strip()), "")
        table.add_row(
            f"{block.file}:{block.line}",
            block.lang or "-",
            directives,
            first_line[:60],
        )
    Console().print(table)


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
        blocks = _load_blocks(_selected_paths(paths, config), root, config)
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


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with suppress(OSError, ValueError):
                reconfigure(encoding="utf-8", errors="replace")
    app()


if __name__ == "__main__":
    main()
