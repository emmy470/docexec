from pathlib import Path

import pytest

from docexec.parser.filters import discover_documents, discover_documents_audited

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


def test_glob_pattern_without_matches_is_rejected() -> None:
    with pytest.raises(ValueError, match="glob pattern matched no files"):
        discover_documents(["docs/*.rst"], root=ROOT)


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


def test_audited_discovery_reports_ignored_files_and_directories(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# Readme\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "docs" / "generated").mkdir()
    (tmp_path / "docs" / "generated" / "old.md").write_text("# Old\n", encoding="utf-8")
    (tmp_path / "draft.md").write_text("# Draft\n", encoding="utf-8")

    discovery = discover_documents_audited(
        [".", "draft.md"],
        root=tmp_path,
        ignore=("docs/generated/**", "draft.md"),
    )

    assert [path.relative_to(tmp_path).as_posix() for path in discovery.documents] == [
        "README.md",
        "docs/guide.md",
    ]
    assert [(item.path, item.kind, item.pattern) for item in discovery.ignored] == [
        ("docs/generated", "directory", "docs/generated/**"),
        ("draft.md", "file", "draft.md"),
    ]
