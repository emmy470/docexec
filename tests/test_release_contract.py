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


def test_standalone_workflows_build_every_native_target() -> None:
    standalone = (ROOT / ".github" / "workflows" / "standalone.yml").read_text(encoding="utf-8")
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    for workflow in (standalone, release):
        for runner in (
            "windows-latest",
            "ubuntu-latest",
            "macos-15",
            "macos-15-intel",
        ):
            assert runner in workflow
        for target in ("windows-x86_64", "linux-x86_64", "macos-arm64", "macos-x86_64"):
            assert target in workflow
        assert "scripts/build_standalone.py" in workflow
    assert "scripts/merge_release_assets.py" in standalone
    assert "pattern: standalone-*" in release
