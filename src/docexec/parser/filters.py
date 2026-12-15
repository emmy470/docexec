"""Discover Markdown documents from files, directories, and glob patterns."""

from __future__ import annotations

import glob
import os
from collections.abc import Sequence
from pathlib import Path

SUFFIXES = {".md", ".mdx"}
IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".nox",
    ".venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


def _walk(directory: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(directory):
        dirnames[:] = sorted(
            name for name in dirnames if name not in IGNORED_DIRS and not name.startswith(".")
        )
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.suffix.lower() in SUFFIXES:
                found.append(path)
    return found


def discover_documents(paths: Sequence[str], *, root: Path) -> list[Path]:
    """Resolve paths to Markdown/MDX files, preserving order and deduplicating."""
    selected: list[Path] = []
    for raw in paths:
        if any(char in raw for char in "*?["):
            matches = [Path(match) for match in glob.glob(raw, recursive=True)]
        else:
            candidate = Path(raw)
            if not candidate.is_absolute():
                candidate = root / candidate
            candidate = candidate.resolve()
            if not candidate.exists():
                raise ValueError(f"path does not exist: {raw}")
            matches = [candidate]

        for match in matches:
            if match.is_dir():
                selected.extend(_walk(match))
            elif match.is_file():
                if match.suffix.lower() not in SUFFIXES:
                    raise ValueError(f"unsupported file type: {match.as_posix()}")
                selected.append(match)

    seen: set[Path] = set()
    documents: list[Path] = []
    for path in selected:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            documents.append(resolved)
    return documents
