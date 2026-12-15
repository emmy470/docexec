"""Render reports as terminal text, JSON, or Markdown."""

from __future__ import annotations


def tail_lines(text: str, limit: int = 20) -> str:
    """Keep the last ``limit`` lines of a process output."""
    lines = text.rstrip("\n").splitlines()
    return "\n".join(lines[-limit:])
