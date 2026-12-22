"""Run the composite GitHub Action without relying on Bash or the GitHub CLI."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path

COMMENT_MARKER = "<!-- docexec-report -->"
GITHUB_ACTIONS_LOGIN = "github-actions[bot]"
MAX_COMMENT_CHARS = 60_000
MAX_SUMMARY_BYTES = 900_000
EXCLUDED_ACTION_ENV = {
    "GITHUB_TOKEN",
    "GITHUB_ENV",
    "GITHUB_OUTPUT",
    "GITHUB_PATH",
    "GITHUB_STEP_SUMMARY",
}
VALID_FAIL_ON = {"fail", "never"}

CheckRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]
CommentPublisher = Callable[[str, Mapping[str, str]], None]


class GitHubApiError(RuntimeError):
    """A GitHub REST API call did not complete successfully."""


def _truthy(value: str | None, *, default: bool = False) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def split_paths(value: str) -> list[str]:
    """Split the comma-separated action input into non-empty path arguments."""
    return [item.strip() for item in value.split(",") if item.strip()]


def build_command(
    paths: list[str],
    *,
    config: str,
    fail_on: str,
) -> list[str]:
    """Build the same Markdown-report CLI invocation used by the Action."""
    command = [sys.executable, "-m", "docexec", "check", *paths]
    if config:
        command.extend(["--config", config])
    command.extend(["--format", "markdown", "--fail-on", fail_on])
    return command


def check_environment(env: Mapping[str, str]) -> dict[str, str]:
    """Keep credentials and workflow control files out of the command runner."""
    return {key: value for key, value in env.items() if key.upper() not in EXCLUDED_ACTION_ENV}


def run_check(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Execute docexec and capture the report and diagnostics separately."""
    return subprocess.run(
        command,
        check=False,
        capture_output=True,
        env=check_environment(os.environ),
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _fence(text: str) -> str:
    longest = max((len(match) for match in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def _diagnostic_report(code: int, stderr: str) -> str:
    detail = stderr.strip() or "docexec did not write a report to stdout."
    fence = _fence(detail)
    return (
        "# docexec report\n\n"
        f"docexec could not produce a Markdown report (exit code `{code}`).\n\n"
        f"{fence}text\n"
        f"{detail}\n"
        f"{fence}\n"
    )


def _report_text(completed: subprocess.CompletedProcess[str]) -> str:
    report = completed.stdout.strip()
    if report:
        return report + "\n"
    code = completed.returncode if completed.returncode in {0, 1, 2} else 2
    return _diagnostic_report(code, completed.stderr)


def _append_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _write_outputs(path: Path, *, exit_code: int, report_path: Path) -> None:
    _append_text(
        path,
        f"exit_code={exit_code}\nreport_path={report_path}\n",
    )


def _comment_text(report: str) -> str:
    available = MAX_COMMENT_CHARS - len(COMMENT_MARKER) - 2
    if len(report) > available:
        note = "\n\n_Report truncated. See the workflow job summary for the full output._\n"
        report = report[: max(0, available - len(note))] + note
    return f"{COMMENT_MARKER}\n{report}"


def _truncate_utf8(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", errors="ignore")


def _summary_text(report: str) -> str:
    if len(report.encode("utf-8")) <= MAX_SUMMARY_BYTES:
        return report
    note = "\n\n_Report truncated in the job summary. See `report_path` for the full output._\n"
    budget = MAX_SUMMARY_BYTES - len(note.encode("utf-8"))
    return _truncate_utf8(report, budget) + note


def _api_request(
    method: str,
    endpoint: str,
    *,
    token: str,
    body: dict[str, object] | None = None,
) -> object:
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    url = f"{api_url}/{endpoint.lstrip('/')}"
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "docexec-action",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise GitHubApiError(f"{method} {url} returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GitHubApiError(f"{method} {url} failed: {exc.reason}") from exc
    if not payload:
        return None
    return json.loads(payload)


def _find_comment(
    repository: str,
    pr_number: int,
    *,
    token: str,
) -> int | None:
    for page in range(1, 6):
        payload = _api_request(
            "GET",
            f"/repos/{repository}/issues/{pr_number}/comments?per_page=100&page={page}",
            token=token,
        )
        if not isinstance(payload, list):
            raise GitHubApiError("comments response was not a list")
        for item in payload:
            if not isinstance(item, dict):
                continue
            user = item.get("user")
            body = item.get("body")
            if (
                isinstance(user, dict)
                and user.get("login") == GITHUB_ACTIONS_LOGIN
                and isinstance(body, str)
                and COMMENT_MARKER in body
                and isinstance(item.get("id"), int)
            ):
                return item["id"]
        if len(payload) < 100:
            break
    return None


def publish_pull_request_comment(report: str, env: Mapping[str, str]) -> None:
    """Create or update the single Action-owned PR report comment."""
    token = env.get("GITHUB_TOKEN", "").strip()
    repository = env.get("GITHUB_REPOSITORY", "").strip()
    pr_number_text = env.get("DOEXEC_PR_NUMBER", "").strip()
    if not token or not repository or not pr_number_text.isdigit():
        raise GitHubApiError("pull-request comment context or token is unavailable")

    pr_number = int(pr_number_text)
    body = {"body": _comment_text(report)}
    existing = _find_comment(repository, pr_number, token=token)
    if existing is None:
        _api_request(
            "POST",
            f"/repos/{repository}/issues/{pr_number}/comments",
            token=token,
            body=body,
        )
    else:
        _api_request(
            "PATCH",
            f"/repos/{repository}/issues/comments/{existing}",
            token=token,
            body=body,
        )


def run_action(
    env: Mapping[str, str],
    *,
    check_runner: CheckRunner = run_check,
    comment_publisher: CommentPublisher = publish_pull_request_comment,
) -> int:
    """Execute the Action contract and return the docexec exit code."""
    fail_on = env.get("DOEXEC_FAIL_ON", "fail").strip() or "fail"
    if fail_on not in VALID_FAIL_ON:
        print(f"unsupported fail_on value: {fail_on}", file=sys.stderr)
        return 2

    paths = split_paths(env.get("DOEXEC_PATHS", ""))
    command = build_command(
        paths,
        config=env.get("DOEXEC_CONFIG", "").strip(),
        fail_on=fail_on,
    )
    try:
        completed = check_runner(command)
        exit_code = completed.returncode if completed.returncode in {0, 1, 2} else 2
        report = _report_text(completed)
        if completed.stderr.strip():
            print(completed.stderr.rstrip(), file=sys.stderr)
    except OSError as exc:
        exit_code = 2
        report = _diagnostic_report(exit_code, f"failed to start docexec: {exc}")
        print(report, file=sys.stderr)

    runner_temp = Path(env.get("RUNNER_TEMP") or tempfile.gettempdir())
    report_path = runner_temp / "docexec-report.md"
    try:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
    except OSError as exc:
        print(f"warning: could not write report to {report_path}: {exc}", file=sys.stderr)

    summary_path = env.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        try:
            _append_text(Path(summary_path), _summary_text(report) + "\n")
        except OSError as exc:
            print(f"warning: could not append the job summary: {exc}", file=sys.stderr)

    output_path = env.get("GITHUB_OUTPUT", "").strip()
    if output_path:
        try:
            _write_outputs(Path(output_path), exit_code=exit_code, report_path=report_path)
        except OSError as exc:
            print(f"warning: could not write Action outputs: {exc}", file=sys.stderr)

    should_comment = env.get("GITHUB_EVENT_NAME") == "pull_request" and _truthy(
        env.get("DOEXEC_COMMENT"), default=True
    )
    if should_comment:
        try:
            comment_publisher(report, env)
        except (GitHubApiError, OSError, json.JSONDecodeError) as exc:
            print(f"warning: could not publish the pull-request comment: {exc}", file=sys.stderr)

    return exit_code


def main() -> int:
    return run_action(os.environ)


if __name__ == "__main__":
    raise SystemExit(main())
