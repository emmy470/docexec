import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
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

    assert job["image"]["name"] == f"ghcr.io/emmy470/docexec:v{__version__}"
    assert job["image"]["entrypoint"] == [""]
    assert job["artifacts"]["when"] == "always"
    assert "${DOEXEC_REPORT}" in job["artifacts"]["paths"]
    assert "${DOEXEC_ERROR_LOG}" in job["artifacts"]["paths"]
    assert any("merge_request_event" in rule["if"] for rule in job["rules"])
    assert any("CI_DEFAULT_BRANCH" in rule["if"] for rule in job["rules"])
    script = "\n".join(job["script"])
    assert "docexec check ${DOEXEC_PATHS}" in script
    assert '--config "${DOEXEC_CONFIG}"' in script
    assert "--format markdown" in script
    assert '--fail-on "${DOEXEC_FAIL_ON}"' in script


def _gitlab_template_script() -> str:
    path = ROOT / "templates" / "gitlab" / "docexec.gitlab-ci.yml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    return "\n".join(payload["docexec"]["script"])


def _usable_bash() -> str:
    bash = shutil.which("bash")
    if bash is None:
        git = shutil.which("git")
        if git is not None:
            root = Path(git).resolve().parent.parent
            for relative in ("bin/bash.exe", "usr/bin/bash.exe"):
                candidate = root / relative
                if candidate.is_file():
                    bash = str(candidate)
                    break
    if bash is None:
        pytest.skip("bash is not available for the GitLab shell contract test")
    try:
        probe = subprocess.run(
            [bash, "-c", "true"],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        pytest.skip("bash cannot execute in this environment")
    if probe.returncode != 0:
        pytest.skip("bash cannot execute in this environment")
    return bash


def _run_gitlab_script(
    bash: str,
    script: str,
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [bash, "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


def test_gitlab_template_shell_contract_simulates_failure_and_config(tmp_path: Path) -> None:
    bash = _usable_bash()
    script = _gitlab_template_script()
    prefix = (
        "docexec() {\n"
        '  printf "%s\\n" "$@" > "$DOEXEC_ARGS_FILE"\n'
        '  printf "REPORT:%s\\n" "$DOEXEC_FAKE_MARKER"\n'
        '  printf "diagnostic\\n" >&2\n'
        '  return "${DOEXEC_FAKE_EXIT:-0}"\n'
        "}\n"
    )
    env = os.environ.copy()
    env.update(
        {
            "DOEXEC_PATHS": "README.md docs",
            "DOEXEC_CONFIG": "",
            "DOEXEC_FAIL_ON": "fail",
            "DOEXEC_REPORT": "docexec-report.md",
            "DOEXEC_ERROR_LOG": "docexec-error.log",
            "DOEXEC_ARGS_FILE": str(tmp_path / "args.txt"),
            "DOEXEC_FAKE_MARKER": "failure",
            "DOEXEC_FAKE_EXIT": "1",
        }
    )
    failed = _run_gitlab_script(bash, prefix + script, tmp_path, env)

    assert failed.returncode == 1
    assert (tmp_path / "docexec-report.md").read_text(encoding="utf-8").strip() == (
        "REPORT:failure"
    )
    assert "diagnostic" in (tmp_path / "docexec-error.log").read_text(encoding="utf-8")
    assert (tmp_path / "args.txt").read_text(encoding="utf-8").splitlines() == [
        "check",
        "README.md",
        "docs",
        "--format",
        "markdown",
        "--fail-on",
        "fail",
    ]

    env.update(
        {
            "DOEXEC_PATHS": "guide.md",
            "DOEXEC_CONFIG": "config dir/docexec.toml",
            "DOEXEC_FAIL_ON": "never",
            "DOEXEC_FAKE_MARKER": "ok",
            "DOEXEC_FAKE_EXIT": "0",
        }
    )
    passed = _run_gitlab_script(bash, prefix + script, tmp_path, env)

    assert passed.returncode == 0
    assert (tmp_path / "args.txt").read_text(encoding="utf-8").splitlines() == [
        "check",
        "guide.md",
        "--config",
        "config dir/docexec.toml",
        "--format",
        "markdown",
        "--fail-on",
        "never",
    ]


def test_gitlab_template_shell_contract_runs_real_docexec(tmp_path: Path) -> None:
    bash = _usable_bash()
    script = _gitlab_template_script()
    (tmp_path / "README.md").write_text(
        '# sample\n\n<!-- docexec: stdout-contains "ok" -->\n```python\nprint("ok")\n```\n',
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = ROOT.as_posix()
    env.update(
        {
            "DOEXEC_PATHS": "README.md",
            "DOEXEC_CONFIG": "",
            "DOEXEC_FAIL_ON": "fail",
            "DOEXEC_REPORT": "docexec-report.md",
            "DOEXEC_ERROR_LOG": "docexec-error.log",
            "DOEXEC_PYTHON": Path(sys.executable).as_posix(),
        }
    )
    prefix = 'docexec() {\n  "$DOEXEC_PYTHON" -m docexec "$@"\n}\n'
    completed = _run_gitlab_script(bash, prefix + script, tmp_path, env)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    report = (tmp_path / "docexec-report.md").read_text(encoding="utf-8")
    assert "1 blocks passed" in report
    assert (tmp_path / "docexec-error.log").read_text(encoding="utf-8") == ""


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
    assert "pipeline has not been executed" in gitlab
    assert "not a sandbox" in pre_commit
    assert "not a hardened security" in container
    assert "untrusted documents" in container
