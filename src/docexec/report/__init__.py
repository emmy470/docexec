"""Render reports as terminal text, JSON, or Markdown."""

from __future__ import annotations

import re


def fence_for(text: str) -> str:
    """Return a Markdown code fence that cannot be closed by ``text``."""
    longest = max((len(match) for match in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def tail_lines(text: str, limit: int = 20) -> str:
    """Keep the last ``limit`` lines of a process output."""
    lines = text.rstrip("\n").splitlines()
    return "\n".join(lines[-limit:])
