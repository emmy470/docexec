"""Build the minimal environment passed to documented commands."""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping

_ALWAYS = {"PATH", "HOME", "LANG", "LC_ALL", "CI"}
_PREFIXES = ("GITHUB_", "RUNNER_")
_EXCLUDED = {
    "GITHUB_TOKEN",
    "GITHUB_ENV",
    "GITHUB_OUTPUT",
    "GITHUB_PATH",
    "GITHUB_STEP_SUMMARY",
}
_WINDOWS = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE"}
_PROXY = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"}


def _lookup(source: Mapping[str, str], name: str) -> tuple[str, str] | None:
    if name in source:
        return name, source[name]
    upper = name.upper()
    for key, value in source.items():
        if key.upper() == upper:
            return key, value
    return None


def missing_env(names: Iterable[str], source: Mapping[str, str]) -> list[str]:
    """Return the requested variables that are absent from the host environment."""
    return [name for name in names if _lookup(source, name) is None]


def build_env(
    *,
    require: Iterable[str] = (),
    allow_network: bool = False,
    base: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Keep only whitelisted variables, plus explicitly required ones."""
    source = dict(os.environ if base is None else base)
    env: dict[str, str] = {}
    for key, value in source.items():
        upper = key.upper()
        if upper in _EXCLUDED:
            continue
        if upper in _ALWAYS or upper in _WINDOWS or upper.startswith(_PREFIXES):
            env[key] = value

    for name in require:
        found = _lookup(source, name)
        if found is not None:
            key, value = found
            env[key] = value

    if not allow_network:
        env = {key: value for key, value in env.items() if key.upper() not in _PROXY}
        env["NO_PROXY"] = "*"
    return env
