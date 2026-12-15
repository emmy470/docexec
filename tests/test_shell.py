from docexec.runner import shell


def test_bash_command_shape(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_bash", lambda: "/bin/bash")

    argv, reason = shell.build_command("bash", "echo hi")

    assert reason == ""
    assert argv == ["/bin/bash", "-euo", "pipefail", "-c", "echo hi"]


def test_bash_missing_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_bash", lambda: None)

    argv, reason = shell.build_command("bash", "echo hi")

    assert argv is None
    assert "bash is not available" in reason


def test_powershell_command_shape(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_powershell", lambda: "pwsh")

    argv, reason = shell.build_command("powershell", "Write-Host hi")

    assert reason == ""
    assert argv == ["pwsh", "-NoProfile", "-NonInteractive", "-Command", "Write-Host hi"]


def test_cmd_command_shape(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_cmd", lambda: r"C:\Windows\cmd.exe")

    argv, reason = shell.build_command("cmd", "echo hi")

    assert reason == ""
    assert argv == [r"C:\Windows\cmd.exe", "/d", "/s", "/c", "echo hi"]


def test_python_blocks_are_shell_executed(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_bash", lambda: "/bin/bash")

    argv, _reason = shell.build_command("python", "print('hi')")

    assert argv == ["/bin/bash", "-euo", "pipefail", "-c", "print('hi')"]


def test_console_blocks_are_shell_executed(monkeypatch) -> None:
    monkeypatch.setattr(shell, "_find_bash", lambda: "/bin/bash")

    argv, _reason = shell.build_command("console", "echo hi")

    assert argv == ["/bin/bash", "-euo", "pipefail", "-c", "echo hi"]


def test_unknown_language_is_skipped() -> None:
    argv, reason = shell.build_command("ruby", "puts 1")

    assert argv is None
    assert "unsupported language" in reason


def test_missing_language_is_skipped() -> None:
    argv, reason = shell.build_command("", "echo hi")

    assert argv is None
    assert reason == "missing language tag"
