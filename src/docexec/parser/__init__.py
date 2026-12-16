"""Document parsing: fenced code blocks plus docexec annotations."""

from __future__ import annotations

from pathlib import Path

from docexec.models import DocBlock
from docexec.parser.directives import build_block
from docexec.parser.markdown import RawBlock, parse_markdown, parse_markdown_file
from docexec.parser.rst import parse_rst, parse_rst_file

__all__ = [
    "DocBlock",
    "RawBlock",
    "parse_document",
    "parse_markdown",
    "parse_rst",
    "parse_text",
]


def parse_text(text: str, *, file: str = "<memory>") -> list[DocBlock]:
    """Parse Markdown or RST text into executable blocks."""
    suffix = Path(file).suffix.lower()
    raw_blocks = parse_rst(text, file=file) if suffix == ".rst" else parse_markdown(text, file=file)
    return [build_block(raw) for raw in raw_blocks]


def parse_document(path: Path, *, root: Path | None = None) -> list[DocBlock]:
    """Parse a supported documentation file into executable blocks."""
    raw_blocks = (
        parse_rst_file(path, root=root)
        if path.suffix.lower() == ".rst"
        else parse_markdown_file(path, root=root)
    )
    return [build_block(raw) for raw in raw_blocks]
