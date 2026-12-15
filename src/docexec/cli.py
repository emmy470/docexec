"""Command-line interface for docexec."""

from __future__ import annotations

from pathlib import Path

import typer

from docexec import __version__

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


@app.command()
def check(
    paths: list[str] | None = typer.Argument(None, help="Files or directories to scan."),
    config: Path | None = typer.Option(None, "--config", help="Optional config file."),
    output_format: str = typer.Option("text", "--format", help="text, json, or markdown."),
    jobs: int = typer.Option(1, "--jobs", "-j", help="Number of parallel workers."),
    fail_on: str = typer.Option("fail", "--fail-on", help="fail or never."),
) -> None:
    """Extract documented commands, run them, and assert the results."""
    del paths, config, output_format, jobs, fail_on
    typer.echo("docexec check is not implemented yet (planned for D7).", err=True)
    raise typer.Exit(code=2)


@app.command()
def init(
    paths: list[str] | None = typer.Argument(None, help="Files or directories to scan."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Only print suggestions."),
) -> None:
    """Suggest annotations for documented commands without editing files."""
    del paths, dry_run
    typer.echo("docexec init is not implemented yet (planned for D8).", err=True)
    raise typer.Exit(code=2)


@app.command("list")
def list_blocks(
    paths: list[str] | None = typer.Argument(None, help="Files or directories to scan."),
) -> None:
    """List documented command blocks and their parsed directives."""
    del paths
    typer.echo("docexec list is not implemented yet (planned for D8).", err=True)
    raise typer.Exit(code=2)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
