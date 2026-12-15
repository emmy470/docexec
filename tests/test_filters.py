from pathlib import Path

import pytest

from docexec.parser.filters import discover_documents

ROOT = Path(__file__).parent / "fixtures" / "discover"


def names(paths: list[Path]) -> list[str]:
    return [path.relative_to(ROOT).as_posix() for path in paths]


def test_single_file() -> None:
    assert names(discover_documents(["README.md"], root=ROOT)) == ["README.md"]


def test_directory_includes_md_and_mdx() -> None:
    assert names(discover_documents(["docs"], root=ROOT)) == ["docs/a.md", "docs/b.mdx"]


def test_recursive_discovery_ignores_known_and_hidden_directories() -> None:
    assert names(discover_documents(["."], root=ROOT)) == [
        "README.md",
        "docs/a.md",
        "docs/b.mdx",
    ]


def test_glob_pattern() -> None:
    pattern = str(ROOT / "docs" / "*.md")
    assert names(discover_documents([pattern], root=ROOT)) == ["docs/a.md"]


def test_paths_are_deduplicated_in_order() -> None:
    assert names(discover_documents(["docs", "docs/a.md"], root=ROOT)) == [
        "docs/a.md",
        "docs/b.mdx",
    ]


def test_missing_path_is_rejected() -> None:
    with pytest.raises(ValueError, match="path does not exist"):
        discover_documents(["missing.md"], root=ROOT)


def test_unsupported_file_type_is_rejected() -> None:
    with pytest.raises(ValueError, match="unsupported file type"):
        discover_documents(["docs/notes.txt"], root=ROOT)
