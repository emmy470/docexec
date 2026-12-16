import tomllib
from pathlib import Path

from docexec import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_version_is_consistent_across_release_sources() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    assert pyproject["project"]["version"] == __version__
    assert f"## [{__version__}]" in changelog


def test_release_workflow_keeps_tag_and_distribution_guards() -> None:
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    publish = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")

    assert "--verify-tag" in release
    assert "RELEASE_TAG" in release
    assert "pypa/gh-action-pypi-publish@release/v1" in publish
