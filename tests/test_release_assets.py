from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_demo_gif_is_publishable() -> None:
    data = (ROOT / "assets" / "docexec-demo.gif").read_bytes()

    assert data[:6] in {b"GIF87a", b"GIF89a"}
    assert int.from_bytes(data[6:8], "little") == 1200
    assert int.from_bytes(data[8:10], "little") == 675
    assert len(data) <= 3 * 1024 * 1024


def test_readme_is_product_documentation() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    english = (ROOT / "README.en.md").read_text(encoding="utf-8")

    assert "assets/docexec-demo.gif" in text
    assert "assets/logo.svg" in text
    assert "CONTRIBUTING.md" in text
    assert "CHANGELOG.md" in text
    assert "工作进度" not in text
    assert "计划书" not in text
    assert "工作进度" not in english
    assert "计划书" not in english


def test_changelog_has_v010_and_author_credit() -> None:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "## [0.1.0] - 2026-12-15" in text
    assert "## [0.2.0] - 2026-12-16" in text
    assert "## [0.3.0] - 2026-12-16" in text
    assert "## [0.4.0] - 2026-12-16" in text
    assert "## [0.5.0] - 2026-12-16" in text
    assert "## [0.5.1] - 2026-12-17" in text
    assert "## [1.0.0] - 2026-12-18" in text
    assert "## [1.0.1] - 2026-12-22" in text
    assert "https://github.com/emmy470" in text
    assert "https://gitee.com/KingSleyF" in text


def test_release_workflows_use_verified_publishing() -> None:
    publish = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    assert "pypa/gh-action-pypi-publish@release/v1" in publish
    assert "environment:" in publish
    assert "id-token: write" in publish
    assert "--verify-tag" in release
    assert "release-notes.md" in release
    assert "manifest.json" in release
    assert "SHA256SUMS" in release
    assert "scripts/merge_release_assets.py" in release
    assert "actions/attest-build-provenance@v4" in release
    assert "attestations: write" in release
    assert "id-token: write" in release
    assert "gh attestation verify" in release
    for target in ("windows-x86_64", "linux-x86_64", "macos-arm64", "macos-x86_64"):
        assert target in release


def test_readme_links_to_standalone_instructions() -> None:
    chinese = (ROOT / "README.md").read_text(encoding="utf-8")
    english = (ROOT / "README.en.md").read_text(encoding="utf-8")

    assert "docs/standalone.md" in chinese
    assert "docs/standalone.md" in english
    assert "SHA256SUMS" in chinese
    assert "SHA256SUMS" in english
    assert "unsigned" in english.lower()


def test_typed_marker_is_shipped() -> None:
    assert (ROOT / "src" / "docexec" / "py.typed").is_file()
