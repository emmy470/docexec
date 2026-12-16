"""Discover Markdown documents from files, directories, and glob patterns."""

from __future__ import annotations

import glob
import os
from collections.abc import Sequence
from fnmatch import fnmatchcase
from pathlib import Path

SUFFIXES = {".md", ".mdx", ".rst"}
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


def _is_ignored(path: Path, *, root: Path, patterns: Sequence[str]) -> bool:
    try:
        relative = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return False
    for pattern in patterns:
        normalized = pattern.replace("\\", "/").rstrip("/")
        if fnmatchcase(relative, normalized):
            return True
        if relative == normalized or relative.startswith(f"{normalized}/"):
            return True
    return False


def _walk(directory: Path, *, root: Path, ignore: Sequence[str]) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(directory):
        current = Path(dirpath)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in IGNORED_DIRS
            and not name.startswith(".")
            and not _is_ignored(current / name, root=root, patterns=ignore)
        )
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.suffix.lower() in SUFFIXES and not _is_ignored(
                path, root=root, patterns=ignore
            ):
                found.append(path)
    return found


def discover_documents(
    paths: Sequence[str], *, root: Path, ignore: Sequence[str] = ()
) -> list[Path]:
    """Resolve paths to supported documents, preserving order and deduplicating."""
    selected: list[Path] = []
    for raw in paths:
        if any(char in raw for char in "*?["):
            pattern = raw if Path(raw).is_absolute() else str(root / raw)
            matches = [Path(match) for match in glob.glob(pattern, recursive=True)]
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
                selected.extend(_walk(match, root=root, ignore=ignore))
            elif match.is_file():
                if match.suffix.lower() not in SUFFIXES:
                    raise ValueError(f"unsupported file type: {match.as_posix()}")
                if not _is_ignored(match, root=root, patterns=ignore):
                    selected.append(match)

    seen: set[Path] = set()
    documents: list[Path] = []
    for path in selected:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            documents.append(resolved)
    return documents
