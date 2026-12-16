from pathlib import Path

import pytest
from typer.testing import CliRunner

from docexec.cli import app
from docexec.config import Config, ConfigError, load_config
from docexec.parser.filters import discover_documents

runner = CliRunner()


def write_config(root: Path, body: str) -> Path:
    path = root / "docexec.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_missing_config_uses_documented_defaults(tmp_path: Path) -> None:
    config = load_config(root=tmp_path)

    assert config == Config()
    assert config.version == 2
    assert config.paths == ("README.md",)
    assert config.baseline is None
    assert config.defaults.timeout == 60
    assert config.defaults.python == ""


def test_valid_config_is_loaded(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        """\
version = 1
paths = ["README.md", "docs"]
ignore = ["docs/generated/**"]

[defaults]
timeout = 90
python = ".venv/bin/python"
""",
    )

    config = load_config(root=tmp_path)

    assert config.paths == ("README.md", "docs")
    assert config.ignore == ("docs/generated/**",)
    assert config.defaults.timeout == 90
    assert config.defaults.python == ".venv/bin/python"


def test_v2_config_accepts_an_explicit_baseline(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        """\
version = 2
paths = ["README.md"]
baseline = "quality/docexec-baseline.json"
""",
    )

    config = load_config(root=tmp_path)

    assert config.version == 2
    assert config.baseline == "quality/docexec-baseline.json"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('version = 3\npaths = ["README.md"]\n', "version must be 1 or 2"),
        ("version = 1\nunknown = true\n", "unknown config key"),
        ('version = 1\nbaseline = "baseline.json"\n', "baseline requires version = 2"),
        ('version = 2\nbaseline = "../baseline.json"\n', "repository root"),
        ('version = 2\nbaseline = "baselines/*.json"\n', "concrete relative file path"),
        ("version = 2\nbaseline = []\n", "relative file path"),
        ("version = 1\npaths = []\n", "paths must contain"),
        ('version = 1\npaths = ["../README.md"]\n', "repository root"),
        ('version = 1\npaths = ["C:/outside"]\n', "relative path"),
        ('version = 1\nignore = ["/outside"]\n', "relative path"),
        ("version = 1\n[defaults]\ntimeout = 0\n", "greater than 0"),
        ("version = 1\n[defaults]\nunknown = true\n", "unknown defaults key"),
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, body: str, message: str) -> None:
    write_config(tmp_path, body)

    with pytest.raises(ConfigError, match=message):
        load_config(root=tmp_path)


def test_explicit_config_must_stay_inside_root(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.toml"
    outside.write_text("version = 1\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="inside the repository root"):
        load_config(Path("../outside.toml"), root=tmp_path)


def test_rst_files_are_discovered_and_ignored(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.rst").write_text("Guide\n", encoding="utf-8")
    (tmp_path / "docs" / "generated").mkdir()
    (tmp_path / "docs" / "generated" / "old.rst").write_text("Old\n", encoding="utf-8")

    found = discover_documents(["docs"], root=tmp_path, ignore=("docs/generated/**",))

    assert [path.relative_to(tmp_path).as_posix() for path in found] == ["docs/guide.rst"]


def test_explicit_ignored_document_is_not_loaded(tmp_path: Path) -> None:
    target = tmp_path / "draft.rst"
    target.write_text("Draft\n", encoding="utf-8")

    assert discover_documents(["draft.rst"], root=tmp_path, ignore=("*.rst",)) == []


def test_cli_uses_config_paths_timeout_and_python(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text("# Readme\n\n```bash\necho hi\n```\n", encoding="utf-8")
    (tmp_path / "guide.rst").write_text(
        "Guide\n\n.. code-block:: bash\n\n   echo hi\n", encoding="utf-8"
    )
    write_config(
        tmp_path,
        """\
version = 1
paths = ["README.md", "guide.rst"]

[defaults]
timeout = 77
python = "configured-python"
""",
    )
    monkeypatch.chdir(tmp_path)
    seen: list[dict[str, object]] = []

    def fake_run(block, **kwargs):
        seen.append(kwargs)
        from docexec.models import BlockResult

        return BlockResult(
            file=block.file,
            line=block.line,
            status="pass",
            exit_code=0,
            duration_ms=0,
        )

    monkeypatch.setattr("docexec.cli.run_block", fake_run)

    result = runner.invoke(app, ["check"])

    assert result.exit_code == 0
    assert seen
    assert all(item["default_timeout_s"] == 77 for item in seen)
    assert all(item["python_executable"] == "configured-python" for item in seen)


def test_cli_python_option_overrides_config(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "README.md").write_text("# Readme\n\n```bash\necho hi\n```\n", encoding="utf-8")
    write_config(
        tmp_path,
        """\
version = 1

[defaults]
python = "configured-python"
""",
    )
    monkeypatch.chdir(tmp_path)
    seen: list[object] = []

    def fake_run(block, **kwargs):
        seen.append(kwargs["python_executable"])
        from docexec.models import BlockResult

        return BlockResult(
            file=block.file,
            line=block.line,
            status="pass",
            exit_code=0,
            duration_ms=0,
        )

    monkeypatch.setattr("docexec.cli.run_block", fake_run)

    result = runner.invoke(app, ["check", "--python", "cli-python"])

    assert result.exit_code == 0
    assert seen == ["cli-python"]


def test_cli_config_error_exits_two(tmp_path: Path, monkeypatch) -> None:
    write_config(tmp_path, "version = 3\n")
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["check"])

    assert result.exit_code == 2
    assert "version must be 1 or 2" in result.output
