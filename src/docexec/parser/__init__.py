"""Document parsing: fenced code blocks plus docexec annotations."""

from __future__ import annotations

from pathlib import Path

from docexec.models import DocBlock
from docexec.parser.directives import build_block
from docexec.parser.markdown import RawBlock, parse_markdown, parse_markdown_file

__all__ = ["DocBlock", "RawBlock", "parse_document", "parse_markdown", "parse_text"]


def parse_text(text: str, *, file: str = "<memory>") -> list[DocBlock]:
    """Parse Markdown text into executable blocks."""
    return [build_block(raw) for raw in parse_markdown(text, file=file)]


def parse_document(path: Path, *, root: Path | None = None) -> list[DocBlock]:
    """Parse a Markdown file into executable blocks."""
    return [build_block(raw) for raw in parse_markdown_file(path, root=root)]
