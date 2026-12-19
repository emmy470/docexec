import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_readme_does_not_overclaim_network_or_sandbox_behavior() -> None:
    text = read("README.md")

    assert "不启用网络" not in text
    assert "报告中会标注" not in text
    assert "不会创建或隔离网络" in text
    assert "不会复制父进程的代理变量" in text
    assert "不是沙箱" in text
    assert "docs/security.md" in text


def test_readme_has_language_switches() -> None:
    chinese = read("README.md")
    english = read("README.en.md")

    assert "README.en.md" in chinese
    assert "README.md" in english
    assert "简体中文" in chinese
    assert "English" in english


def test_faq_is_short_and_points_to_security_boundary() -> None:
    text = read("docs/faq.md")

    assert "不启用网络" not in text
    assert len(re.findall(r"^## ", text, flags=re.MULTILINE)) <= 10
    assert "[Security](security.md)" in text
    assert "does not sandbox" in text
    assert "does not copy inherited proxy values" in text
    assert "code-block" in text or ".rst" in text


def test_security_document_states_actual_boundary() -> None:
    text = read("docs/security.md")

    assert "filesystem jail" in text
    assert "network isolation" in text
    assert "GITHUB_TOKEN" in text
    for name in (
        "GITHUB_ENV",
        "GITHUB_OUTPUT",
        "GITHUB_PATH",
        "GITHUB_STEP_SUMMARY",
    ):
        assert name in text
    assert "require-env" in text
    assert "does not grant network access" in text
    assert "does not copy" in text
    assert "Proxy values can be passed" in text
    assert "pull_request_target" in text


def test_security_policy_entry_documents_private_reporting() -> None:
    text = read(".github/SECURITY.md")

    assert "security/advisories/new" in text
    assert "../docs/security.md" in text
    assert "1.x" in text


def test_publishable_content_exists_and_has_expected_length() -> None:
    chinese = read("docs/articles/why-doc-commands-rotate.zh.md")
    english = read("docs/articles/why-doc-commands-rotate.md")
    launch = read("docs/launch-kit.md")

    assert len(re.findall(r"[\u4e00-\u9fff]", chinese)) >= 1100
    assert len(re.findall(r"\b[A-Za-z]+\b", english)) >= 700
    assert "Show HN" in launch
    assert "V2EX" in launch
    assert "allow-network" in launch


def test_relative_markdown_links_resolve() -> None:
    sources = [
        ROOT / "README.md",
        ROOT / "README.en.md",
        ROOT / "docs" / "faq.md",
        ROOT / "docs" / "security.md",
        ROOT / "docs" / "roadmap.md",
        ROOT / "docs" / "issue-triage.md",
        ROOT / "docs" / "configuration.md",
        ROOT / "docs" / "migrations.md",
        ROOT / "docs" / "json-report.md",
        ROOT / "docs" / "exit-codes.md",
        ROOT / "docs" / "standalone.md",
        ROOT / "docs" / "github-action.md",
        ROOT / "docs" / "gitlab-ci.md",
        ROOT / "docs" / "pre-commit.md",
        ROOT / "docs" / "container.md",
        ROOT / "docs" / "baseline.md",
        ROOT / "docs" / "links.md",
        ROOT / "docs" / "extensions.md",
        ROOT / "docs" / "performance.md",
        ROOT / "docs" / "compatibility.md",
        ROOT / ".github" / "SECURITY.md",
    ]
    link_pattern = re.compile(r"\]\((?!https?://)([^)#]+\.md)(?:#[^)]*)?\)")

    for source in sources:
        for target in link_pattern.findall(source.read_text(encoding="utf-8")):
            assert (source.parent / target).resolve().is_file(), (
                f"broken link in {source.relative_to(ROOT)}: {target}"
            )


def test_extension_and_link_docs_keep_their_boundaries_explicit() -> None:
    extensions = read("docs/extensions.md")
    links = read("docs/links.md")

    assert "does not include a dynamic plugin loader" in extensions
    assert "separate, opt-in capability" in links
    assert "skipped by default" in links
    assert "not a network sandbox" in links
