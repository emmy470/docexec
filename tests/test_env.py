from docexec.runner.env import build_env, missing_env

BASE = {
    "PATH": "/bin",
    "HOME": "/home/user",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
    "CI": "true",
    "GITHUB_TOKEN": "token",
    "GITHUB_SHA": "abc123",
    "GITHUB_ENV": "/tmp/github-env",
    "GITHUB_OUTPUT": "/tmp/github-output",
    "GITHUB_PATH": "/tmp/github-path",
    "GITHUB_STEP_SUMMARY": "/tmp/github-summary",
    "RUNNER_OS": "Linux",
    "SECRET": "do-not-leak",
    "HTTP_PROXY": "http://proxy",
    "SYSTEMROOT": r"C:\Windows",
    "COMSPEC": r"C:\Windows\cmd.exe",
}


def test_whitelist_excludes_secrets_and_unknown_variables() -> None:
    env = build_env(base=BASE)

    assert env["PATH"] == "/bin"
    assert env["HOME"] == "/home/user"
    assert env["GITHUB_SHA"] == "abc123"
    assert env["RUNNER_OS"] == "Linux"
    for excluded in (
        "GITHUB_TOKEN",
        "GITHUB_ENV",
        "GITHUB_OUTPUT",
        "GITHUB_PATH",
        "GITHUB_STEP_SUMMARY",
    ):
        assert excluded not in env
    assert "SECRET" not in env


def test_windows_runtime_variables_are_kept() -> None:
    env = build_env(base=BASE)

    assert env["SYSTEMROOT"] == r"C:\Windows"
    assert env["COMSPEC"] == r"C:\Windows\cmd.exe"


def test_require_adds_explicit_variables() -> None:
    env = build_env(require=["SECRET"], base=BASE)

    assert env["SECRET"] == "do-not-leak"


def test_require_explicitly_re_enables_excluded_github_variables() -> None:
    env = build_env(
        require=["github_token", "GITHUB_STEP_SUMMARY"],
        base=BASE,
    )

    assert env["GITHUB_TOKEN"] == "token"
    assert env["GITHUB_STEP_SUMMARY"] == "/tmp/github-summary"
    assert "GITHUB_ENV" not in env
    assert "GITHUB_OUTPUT" not in env
    assert "GITHUB_PATH" not in env


def test_require_is_case_insensitive_and_keeps_original_name() -> None:
    env = build_env(require=["path"], base=BASE)

    assert env["PATH"] == "/bin"
    assert "path" not in env


def test_proxy_is_removed_and_no_proxy_is_pinned() -> None:
    env = build_env(base=BASE)

    assert "HTTP_PROXY" not in env
    assert env["NO_PROXY"] == "*"


def test_allow_network_does_not_pin_no_proxy() -> None:
    env = build_env(base=BASE, allow_network=True)

    assert "NO_PROXY" not in env
    assert "HTTP_PROXY" not in env


def test_missing_env_is_case_insensitive() -> None:
    assert missing_env(["path", "GITHUB_TOKEN"], BASE) == []
    assert missing_env(["MISSING"], BASE) == ["MISSING"]
