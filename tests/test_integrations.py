import subprocess
import sys
from pathlib import Path

import yaml

from docexec import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_pre_commit_manifest_contract() -> None:
    path = ROOT / ".pre-commit-hooks.yaml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))

    assert isinstance(payload, list)
    hook = payload[0]
    assert hook["id"] == "docexec"
    assert hook["entry"] == "docexec check"
    assert hook["language"] == "python"
    assert hook["types_or"] == ["markdown", "mdx", "rst"]
    assert hook["pass_filenames"] is True
    assert hook["require_serial"] is True

    validation = subprocess.run(
        [sys.executable, "-m", "pre_commit", "validate-manifest", str(path)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert validation.returncode == 0, validation.stderr


def test_gitlab_template_runs_the_container_and_keeps_artifacts() -> None:
    path = ROOT / "templates" / "gitlab" / "docexec.gitlab-ci.yml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    job = payload["docexec"]

    assert job["image"]["name"] == "ghcr.io/emmy470/docexec:v0.4.0"
    assert job["image"]["entrypoint"] == [""]
    assert job["artifacts"]["when"] == "always"
    assert "${DOEXEC_REPORT}" in job["artifacts"]["paths"]
    assert any("merge_request_event" in rule["if"] for rule in job["rules"])
    assert any("CI_DEFAULT_BRANCH" in rule["if"] for rule in job["rules"])
    script = "\n".join(job["script"])
    assert "docexec check ${DOEXEC_PATHS}" in script
    assert "--format markdown" in script
    assert '--fail-on "${DOEXEC_FAIL_ON}"' in script


def test_container_image_has_oci_metadata_and_a_non_root_user() -> None:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "FROM python:3.11-slim AS builder" in text
    assert "org.opencontainers.image.title" in text
    assert "org.opencontainers.image.source" in text
    assert "org.opencontainers.image.licenses" in text
    assert f"ARG DOEXEC_VERSION={__version__}" in text
    assert "USER 10001:10001" in text
    assert 'ENTRYPOINT ["docexec"]' in text
    assert 'CMD ["--help"]' in text
    assert "bash" in text
    assert "git" in text


def test_container_workflow_smokes_and_publishes_both_architectures() -> None:
    text = (ROOT / ".github" / "workflows" / "container.yml").read_text(encoding="utf-8")
    payload = yaml.load(text, Loader=yaml.BaseLoader)

    assert payload["permissions"]["contents"] == "read"
    assert "linux/amd64" in text
    assert "linux/arm64" in text
    assert "ghcr.io/emmy470/docexec" in text
    assert "packages: write" in text
    assert "pull_request" in text
    assert "provenance: true" in text
    assert "sbom: true" in text
    assert "docexec:smoke" in text
    assert "examples/ops-docs/README.md" in text
    assert "gha,scope=docexec-smoke" in text


def test_integration_docs_keep_the_execution_boundary_explicit() -> None:
    gitlab = (ROOT / "docs" / "gitlab-ci.md").read_text(encoding="utf-8")
    pre_commit = (ROOT / "docs" / "pre-commit.md").read_text(encoding="utf-8")
    container = (ROOT / "docs" / "container.md").read_text(encoding="utf-8")

    assert "not a security sandbox" in gitlab
    assert "not a sandbox" in pre_commit
    assert "not a hardened security" in container
    assert "untrusted documents" in container
