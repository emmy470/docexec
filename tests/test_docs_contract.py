import re
import tomllib
from pathlib import Path

import yaml
from typer.main import get_command

from docexec import __version__
from docexec.cli import app
from docexec.parser import parse_markdown

ROOT = Path(__file__).resolve().parents[1]
COMMAND_RE = re.compile(r"^\s*(?:\$\s*)?docexec\s+(?P<command>[A-Za-z][A-Za-z0-9_-]*)")
SUPPORTED_PYTHON_VERSIONS = ["3.11", "3.12", "3.13", "3.14"]
SUPPORTED_CI_OSES = ["ubuntu-latest", "windows-latest", "macos-latest"]


def documented_commands(path: Path) -> set[str]:
    commands: set[str] = set()
    for block in parse_markdown(path.read_text(encoding="utf-8"), file=path.as_posix()):
        for line in block.code.splitlines():
            if line.lstrip().startswith("#"):
                continue
            match = COMMAND_RE.match(line)
            if match is None:
                continue
            command = match.group("command")
            if command in {"--help", "-h", "--version"}:
                continue
            commands.add(command)
    return commands


def test_readme_and_docs_use_registered_commands() -> None:
    registered = set(get_command(app).commands)
    sources = [
        ROOT / "README.md",
        ROOT / "README.en.md",
        ROOT / "docs" / "github-action.md",
        ROOT / "docs" / "configuration.md",
        ROOT / "docs" / "migrations.md",
        ROOT / "docs" / "issue-triage.md",
        ROOT / "docs" / "standalone.md",
        ROOT / "docs" / "gitlab-ci.md",
        ROOT / "docs" / "pre-commit.md",
        ROOT / "docs" / "container.md",
        ROOT / "docs" / "baseline.md",
        ROOT / "docs" / "links.md",
        ROOT / "docs" / "extensions.md",
    ]

    for source in sources:
        assert documented_commands(source) <= registered, source


def test_roadmap_names_target_platforms_and_channels() -> None:
    text = (ROOT / "docs" / "roadmap.md").read_text(encoding="utf-8")

    for target in (
        "Windows x86_64",
        "Linux x86_64",
        "macOS arm64",
        "macOS x86_64",
        "v0.3",
        "v0.2",
        "v0.4",
        "v0.5",
        "v1.0",
        "GitHub Action",
        "GitLab CI",
        "pre-commit",
        "OCI",
    ):
        assert target in text


def test_issue_forms_collect_reproduction_evidence() -> None:
    templates = ROOT / ".github" / "ISSUE_TEMPLATE"
    for name in ("bug_report.yml", "feature_request.yml", "docs_drift.yml"):
        text = (templates / name).read_text(encoding="utf-8")
        assert "validations:" in text
        assert "required: true" in text
        assert "type: textarea" in text

    config = (templates / "config.yml").read_text(encoding="utf-8")
    assert "blank_issues_enabled: false" in config
    assert "security/advisories/new" in config


def test_drift_and_platform_workflows_are_present() -> None:
    drift = (ROOT / ".github" / "workflows" / "docs-drift.yml").read_text(encoding="utf-8")
    platform = (ROOT / ".github" / "workflows" / "platform-smoke.yml").read_text(encoding="utf-8")
    standalone = (ROOT / ".github" / "workflows" / "standalone.yml").read_text(encoding="utf-8")

    assert "docexec check examples/cli-tool/README.md" in drift
    assert "examples/python-native/README.md" in drift
    assert "examples/rst-guide/guide.rst" in drift
    assert "examples/ops-docs/README.md" in drift
    assert "tests/test_docs_contract.py" in drift
    for runner in ("ubuntu-latest", "windows-latest", "macos-latest"):
        assert runner in platform
    assert "docexec --version" in platform
    assert "docexec --help" in platform
    assert "macos-15-intel" in standalone
    assert "archive" in (ROOT / "scripts" / "build_standalone.py").read_text(encoding="utf-8")


def test_python_support_matrix_is_locked() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["requires-python"] == ">=3.11"
    classifiers = set(project["classifiers"])
    for version in SUPPORTED_PYTHON_VERSIONS:
        assert f"Programming Language :: Python :: {version}" in classifiers

    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    ci_matrix = ci["jobs"]["test"]["strategy"]["matrix"]
    assert ci_matrix["os"] == SUPPORTED_CI_OSES
    assert ci_matrix["python-version"] == SUPPORTED_PYTHON_VERSIONS

    platform = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "platform-smoke.yml").read_text(encoding="utf-8")
    )
    smoke_matrix = platform["jobs"]["native-cli"]["strategy"]["matrix"]
    assert smoke_matrix["os"] == SUPPORTED_CI_OSES
    assert smoke_matrix["python-version"] == SUPPORTED_PYTHON_VERSIONS

    for doc in ("README.md", "README.en.md", "CONTRIBUTING.md", "docs/roadmap.md"):
        assert "3.11–3.14" in (ROOT / doc).read_text(encoding="utf-8"), doc


def test_standalone_documentation_states_integrity_limits() -> None:
    text = (ROOT / "docs" / "standalone.md").read_text(encoding="utf-8")

    for phrase in (
        "Windows x86_64",
        "Linux x86_64",
        "macOS arm64",
        "macOS x86_64",
        "unsigned",
        "SHA256SUMS",
        "manifest.json",
        "python3",
        "Gatekeeper",
        "SmartScreen",
        "gh attestation verify",
        "scripts/verify_release.py",
    ):
        assert phrase in text


def test_configuration_and_report_contracts_are_documented() -> None:
    config = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    report = (ROOT / "docs" / "json-report.md").read_text(encoding="utf-8")
    migration = (ROOT / "docs" / "migrations.md").read_text(encoding="utf-8")

    for key in ("version", "paths", "ignore", "baseline", "timeout", "python"):
        assert f"`{key}`" in config
    assert "glob in `paths` that matches no files" in config
    exit_codes = (ROOT / "docs" / "exit-codes.md").read_text(encoding="utf-8")
    assert "glob matching no files" in exit_codes
    assert "schema_version" in report
    assert "code_start_line" in report
    assert "Compatibility policy" in report
    assert "python` blocks now run" in migration
    assert "From 1.0.1 to 1.0.2" in migration
    assert "From 1.0.0 to 1.0.1" in migration
    assert "From 0.5.x to 1.0.0" in migration
    assert "From 0.5.0 to 0.5.1" in migration
    assert "From 0.3.x to 0.4.0" in migration
    assert "From 0.4.x to 0.5.0" in migration
    compatibility = (ROOT / "docs" / "compatibility.md").read_text(encoding="utf-8")
    assert "Additive JSON fields" in compatibility
    assert "Deprecation window" in compatibility
    assert "90 days" in compatibility


def test_action_and_container_guides_state_permissions_and_boundaries() -> None:
    action = (ROOT / "docs" / "github-action.md").read_text(encoding="utf-8")
    container = (ROOT / "docs" / "container.md").read_text(encoding="utf-8")
    roadmap = (ROOT / "docs" / "roadmap.md").read_text(encoding="utf-8")

    assert "pull-requests: write" in action
    assert "comment failure" in action.lower()
    assert "not a security sandbox" in action
    assert "linux/amd64" in container
    assert "linux/arm64" in container
    assert "not a hardened security" in container
    assert f"Current release: **v{__version__}**" in roadmap


def test_dependabot_tracks_python_and_actions_dependencies() -> None:
    path = ROOT / ".github" / "dependabot.yml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))

    assert payload["version"] == 2
    updates = payload["updates"]
    assert {entry["package-ecosystem"] for entry in updates} == {
        "github-actions",
        "pip",
    }
    for entry in updates:
        assert entry["directory"] == "/"
        assert entry["schedule"]["interval"] == "weekly"
        assert entry["groups"]
