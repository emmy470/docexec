"""Stable configuration contract for docexec repositories."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any

DEFAULT_CONFIG_NAME = "docexec.toml"
DEFAULT_PATHS = ("README.md",)
DEFAULT_TIMEOUT_S = 60
CONFIG_VERSION = 2
SUPPORTED_CONFIG_VERSIONS = {1, 2}


class ConfigError(ValueError):
    """A configuration file does not match the public contract."""


@dataclass(frozen=True, slots=True)
class Defaults:
    """Execution defaults that a block can still override."""

    timeout: int = DEFAULT_TIMEOUT_S
    python: str = ""


@dataclass(frozen=True, slots=True)
class Config:
    """Validated repository configuration."""

    version: int = CONFIG_VERSION
    paths: tuple[str, ...] = DEFAULT_PATHS
    ignore: tuple[str, ...] = ()
    baseline: str | None = None
    defaults: Defaults = field(default_factory=Defaults)


def _relative_pattern(value: str, *, field_name: str) -> str:
    if (
        not value
        or value.startswith(("~", "/", "\\"))
        or Path(value).drive
        or PureWindowsPath(value).drive
        or Path(value).is_absolute()
    ):
        raise ConfigError(f"{field_name} must be a non-empty relative path or glob")
    parts = Path(value).parts
    if ".." in parts:
        raise ConfigError(f"{field_name} must stay inside the repository root")
    return value


def _string_list(value: object, *, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{field_name} must be an array of strings")
    return tuple(_relative_pattern(item, field_name=field_name) for item in value)


def _table(value: object, *, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{field_name} must be a TOML table")
    return value


def _unknown_keys(value: dict[str, Any], allowed: set[str], *, field_name: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ConfigError(f"unknown {field_name} key(s): {', '.join(unknown)}")


def _parse_config(raw: dict[str, Any]) -> Config:
    version = raw.get("version")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version not in SUPPORTED_CONFIG_VERSIONS
    ):
        raise ConfigError("version must be 1 or 2")

    allowed = {"version", "paths", "ignore", "defaults"}
    _unknown_keys(raw, allowed | {"baseline"}, field_name="config")
    if "baseline" in raw and version < 2:
        raise ConfigError("baseline requires version = 2")

    paths = _string_list(raw.get("paths", list(DEFAULT_PATHS)), field_name="paths")
    if not paths:
        raise ConfigError("paths must contain at least one path")
    ignore = _string_list(raw.get("ignore", []), field_name="ignore")

    baseline: str | None = None
    if "baseline" in raw:
        baseline_value = raw["baseline"]
        if not isinstance(baseline_value, str):
            raise ConfigError("baseline must be a relative file path")
        baseline = _relative_pattern(baseline_value, field_name="baseline")
        if any(char in baseline for char in "*?["):
            raise ConfigError("baseline must be a concrete relative file path")

    defaults_raw = _table(raw.get("defaults", {}), field_name="defaults")
    _unknown_keys(defaults_raw, {"timeout", "python"}, field_name="defaults")

    timeout = defaults_raw.get("timeout", DEFAULT_TIMEOUT_S)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ConfigError("defaults.timeout must be an integer greater than 0")

    python = defaults_raw.get("python", "")
    if not isinstance(python, str):
        raise ConfigError("defaults.python must be a string")
    if python and not python.strip():
        raise ConfigError("defaults.python must not be blank")

    return Config(
        version=version,
        paths=paths,
        ignore=ignore,
        baseline=baseline,
        defaults=Defaults(timeout=timeout, python=python),
    )


def load_config(path: Path | None = None, *, root: Path | None = None) -> Config:
    """Load ``docexec.toml`` or return the documented defaults."""
    resolved_root = (root or Path.cwd()).resolve()
    candidate = (
        resolved_root / DEFAULT_CONFIG_NAME
        if path is None
        else (path if path.is_absolute() else resolved_root / path)
    )
    candidate = candidate.resolve()
    if path is not None and not candidate.is_relative_to(resolved_root):
        raise ConfigError("config path must stay inside the repository root")
    if not candidate.exists():
        if path is None:
            return Config()
        raise ConfigError(f"config does not exist: {path}")
    if not candidate.is_file():
        raise ConfigError(f"config is not a file: {path or DEFAULT_CONFIG_NAME}")

    try:
        raw = tomllib.loads(candidate.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read config {candidate}: {exc}") from exc
    return _parse_config(raw)
