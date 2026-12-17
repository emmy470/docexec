import json
import urllib.error
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docexec.cli import app
from docexec.links import (
    _SafeRedirectHandler,
    check_documents,
    check_remote_url,
    extract_links,
)

runner = CliRunner()


def test_markdown_link_extraction_skips_fenced_code_blocks(tmp_path: Path) -> None:
    document = tmp_path / "README.md"
    document.write_text(
        "# Readme\n\n"
        "[guide](docs/guide.md)\n\n"
        "![logo](assets/logo.png)\n\n"
        "[reference][site]\n\n"
        "[site]: https://example.com/docs\n\n"
        "```markdown\n"
        "[not-a-link](missing.md)\n"
        "```\n",
        encoding="utf-8",
    )

    links = extract_links(document, root=tmp_path)

    assert [(link.line, link.target) for link in links] == [
        (3, "docs/guide.md"),
        (5, "assets/logo.png"),
        (7, "https://example.com/docs"),
    ]


def test_rst_link_extraction_skips_code_blocks(tmp_path: Path) -> None:
    document = tmp_path / "guide.rst"
    document.write_text(
        "Guide\n=====\n\n"
        ".. _site: https://example.com\n"
        ".. image:: assets/logo.png\n\n"
        "`Docs <docs/guide.md>`_\n\n"
        ".. code-block:: python\n\n"
        '   print("[not-a-link](missing.md)")\n',
        encoding="utf-8",
    )

    links = extract_links(document, root=tmp_path)

    assert [(link.line, link.target) for link in links] == [
        (4, "https://example.com"),
        (5, "assets/logo.png"),
        (7, "docs/guide.md"),
    ]


def test_local_link_checking_and_offline_remote_skips(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    readme = tmp_path / "README.md"
    readme.write_text(
        "[ok](docs/guide.md)\n"
        "[dir](docs)\n"
        "[missing](missing.md)\n"
        "[fragment](#section)\n"
        "[escape](../outside.md)\n"
        "[mail](mailto:test@example.com)\n"
        "[remote](https://example.com)\n"
        "[drive](C:/outside.md)\n",
        encoding="utf-8",
    )

    results, _duration = check_documents(
        [readme],
        root=tmp_path,
        online=False,
    )
    by_target = {result.target: result for result in results}

    assert by_target["docs/guide.md"].status == "ok"
    assert by_target["docs"].status == "ok"
    assert by_target["missing.md"].status == "fail"
    assert by_target["missing.md"].message == "target does not exist"
    assert by_target["#section"].status == "skip"
    assert by_target["../outside.md"].status == "fail"
    assert "escapes the repository root" in by_target["../outside.md"].message
    assert by_target["mailto:test@example.com"].status == "skip"
    assert by_target["https://example.com"].status == "skip"
    assert "pass --online" in by_target["https://example.com"].message
    assert by_target["C:/outside.md"].status == "fail"


def test_online_links_are_deduplicated_and_guarded(tmp_path: Path, monkeypatch) -> None:
    first = tmp_path / "README.md"
    first.write_text(
        "[one](https://example.com/a)\n"
        "[same](https://example.com/a)\n"
        "[bad](https://bad.example/x)\n",
        encoding="utf-8",
    )
    second = tmp_path / "guide.md"
    second.write_text("[again](https://example.com/a)\n", encoding="utf-8")
    calls: list[str] = []

    def fake_remote(
        url: str,
        *,
        timeout_s: float = 10.0,
        allow_private_network: bool = False,
    ) -> tuple[bool, int | None, str]:
        del timeout_s, allow_private_network
        calls.append(url)
        if "bad.example" in url:
            return False, 404, "HTTP 404"
        return True, 200, "HTTP 200"

    monkeypatch.setattr("docexec.links.check_remote_url", fake_remote)

    results, _duration = check_documents([first, second], root=tmp_path, online=True, jobs=2)

    assert sorted(calls) == ["https://bad.example/x", "https://example.com/a"]
    assert [result.status for result in results] == ["ok", "ok", "fail", "ok"]
    assert results[2].status_code == 404


def test_remote_links_reject_private_targets_credentials_and_redirects() -> None:
    ok, status_code, message = check_remote_url("http://127.0.0.1:9/secret", timeout_s=0.1)
    assert not ok
    assert status_code is None
    assert "refuses non-public address" in message

    ok, status_code, message = check_remote_url(
        "https://user@example.com/",
        timeout_s=0.1,
    )
    assert not ok
    assert status_code is None
    assert "credentials in URLs" in message

    handler = _SafeRedirectHandler(allow_private_network=False)
    with pytest.raises(urllib.error.URLError, match="non-public address"):
        handler.redirect_request(
            None,
            None,
            302,
            "Found",
            {},
            "http://169.254.169.254/latest/meta-data/",
        )


def test_cli_links_reports_json_text_and_exit_code(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "[ok](guide.md)\n[missing](missing.md)\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["links", "README.md", "--format", "json"])
    payload = json.loads(result.output)

    assert result.exit_code == 1
    assert payload["schema_version"] == 1
    assert payload["summary"]["ok"] == 1
    assert payload["summary"]["fail"] == 1
    assert payload["links"][1]["message"] == "target does not exist"

    text = runner.invoke(app, ["links", "README.md"])
    assert text.exit_code == 1
    assert "docexec links" in text.output
    assert "失败 1" in text.output
    assert "missing.md" in text.output


def test_cli_links_online_is_explicit_and_ignored_paths_are_reported(
    tmp_path: Path, monkeypatch
) -> None:
    (tmp_path / "docs" / "generated").mkdir(parents=True)
    (tmp_path / "docs" / "guide.md").write_text("[site](https://example.com)\n", encoding="utf-8")
    (tmp_path / "docs" / "generated" / "old.md").write_text(
        "[missing](missing.md)\n", encoding="utf-8"
    )
    (tmp_path / "docexec.toml").write_text(
        'version = 2\npaths = ["docs"]\nignore = ["docs/generated/**"]\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "docexec.links.check_remote_url",
        lambda url, **kwargs: (True, 200, "HTTP 200"),
    )

    offline = runner.invoke(app, ["links", "--format", "json"])
    offline_payload = json.loads(offline.output)
    assert offline.exit_code == 0
    assert offline_payload["summary"] == {
        "ok": 0,
        "fail": 0,
        "skip": 1,
        "ignored_paths": 1,
        "duration_ms": offline_payload["summary"]["duration_ms"],
    }
    assert offline_payload["ignored_paths"] == [
        {
            "path": "docs/generated",
            "kind": "directory",
            "pattern": "docs/generated/**",
        }
    ]

    online = runner.invoke(app, ["links", "--online", "--format", "json"])
    online_payload = json.loads(online.output)
    assert online.exit_code == 0
    assert online_payload["summary"]["ok"] == 1
    assert online_payload["summary"]["ignored_paths"] == 1


def test_cli_links_validates_options(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text("# Readme\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert runner.invoke(app, ["links", "--timeout", "0"]).exit_code == 2
    assert runner.invoke(app, ["links", "--jobs", "0"]).exit_code == 2
    assert runner.invoke(app, ["links", "--format", "xml"]).exit_code == 2


def test_markdown_link_line_numbers_for_encoded_targets_and_references(
    tmp_path: Path,
) -> None:
    document = tmp_path / "README.md"
    document.write_text(
        "# Title\n"
        "\n"
        "Intro line\n"
        "[file](<docs/my file.md>) after\n"
        "\n"
        "Paragraph starts\n"
        "second line [reference][site]\n"
        "\n"
        "[site]: docs/guide.md\n",
        encoding="utf-8",
    )

    links = extract_links(document, root=tmp_path)

    assert [(link.line, link.target) for link in links] == [
        (4, "docs/my%20file.md"),
        (7, "docs/guide.md"),
    ]


def test_malformed_remote_url_is_reported_without_aborting(tmp_path: Path) -> None:
    document = tmp_path / "guide.rst"
    document.write_text("Title\n=====\n\n.. _bad: http://[::1\n", encoding="utf-8")

    results, _duration = check_documents([document], root=tmp_path, online=True, timeout_s=0.1)

    assert len(results) == 1
    assert results[0].status == "fail"
    assert results[0].kind == "remote"
    assert "invalid URL" in results[0].message

    ok, status_code, message = check_remote_url("http://[::1", timeout_s=0.1)
    assert ok is False
    assert status_code is None
    assert "invalid URL" in message


def test_cli_links_reports_malformed_url_as_link_failure(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "guide.rst").write_text(
        "Title\n=====\n\n.. _bad: http://[::1\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["links", "guide.rst", "--online", "--format", "json"])
    payload = json.loads(result.output)

    assert result.exit_code == 1
    assert payload["summary"]["fail"] == 1
    assert payload["links"][0]["status"] == "fail"
    assert "invalid URL" in payload["links"][0]["message"]
