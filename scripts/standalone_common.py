"""Shared contracts for standalone artifact builds and releases."""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

SCHEMA_VERSION = 1
SUPPORTED_PLATFORMS = ("windows", "linux", "macos")
SUPPORTED_ARCHES = ("x86_64", "arm64")


class StandaloneError(ValueError):
    """Raised when a standalone build or manifest violates its contract."""


@dataclass(frozen=True, slots=True)
class TargetSpec:
    platform: str
    arch: str
    extension: str
    archive_format: str
    executable: str

    @property
    def target(self) -> str:
        return f"{self.platform}-{self.arch}"


TARGET_SPECS = {
    ("windows", "x86_64"): TargetSpec(
        platform="windows",
        arch="x86_64",
        extension=".zip",
        archive_format="zip",
        executable="docexec.exe",
    ),
    ("linux", "x86_64"): TargetSpec(
        platform="linux",
        arch="x86_64",
        extension=".tar.gz",
        archive_format="gztar",
        executable="docexec",
    ),
    ("macos", "arm64"): TargetSpec(
        platform="macos",
        arch="arm64",
        extension=".tar.gz",
        archive_format="gztar",
        executable="docexec",
    ),
    ("macos", "x86_64"): TargetSpec(
        platform="macos",
        arch="x86_64",
        extension=".tar.gz",
        archive_format="gztar",
        executable="docexec",
    ),
}
EXPECTED_TARGETS = frozenset(spec.target for spec in TARGET_SPECS.values())
REQUIRED_MANIFEST_FIELDS = frozenset(
    {
        "schema_version",
        "version",
        "commit",
        "platform",
        "arch",
        "python",
        "built_at",
        "filename",
        "sha256",
        "size_bytes",
        "executable",
        "smoke_tests",
    }
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def read_project_version(root: Path) -> str:
    """Read and cross-check the project versions used by a build."""
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    version = str(pyproject["project"]["version"])
    source = (root / "src" / "docexec" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"$', source, flags=re.MULTILINE)
    if match is None:
        raise StandaloneError("src/docexec/__init__.py does not define __version__")
    if match.group(1) != version:
        raise StandaloneError(
            f"version mismatch: pyproject.toml={version}, __version__={match.group(1)}"
        )
    return version


def normalize_arch(machine: str) -> str:
    """Normalize common machine names to release architecture names."""
    normalized = machine.strip().lower()
    if normalized in {"x86_64", "amd64", "x64"}:
        return "x86_64"
    if normalized in {"arm64", "aarch64"}:
        return "arm64"
    raise StandaloneError(f"unsupported host architecture: {machine}")


def target_spec(platform: str, arch: str) -> TargetSpec:
    """Return the release contract for a supported target."""
    try:
        return TARGET_SPECS[(platform, arch)]
    except KeyError as exc:
        raise StandaloneError(f"unsupported standalone target: {platform}-{arch}") from exc


def artifact_stem(version: str, target: str) -> str:
    return f"docexec-v{version}-{target}"


def archive_filename(version: str, spec: TargetSpec) -> str:
    return f"{artifact_stem(version, spec.target)}{spec.extension}"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_manifest_fields(payload: object) -> dict[str, object]:
    """Validate common manifest fields and return a typed mapping."""
    if not isinstance(payload, dict):
        raise StandaloneError("manifest must be a JSON object")
    missing = REQUIRED_MANIFEST_FIELDS - payload.keys()
    if missing:
        raise StandaloneError(f"manifest is missing fields: {', '.join(sorted(missing))}")
    if isinstance(payload["schema_version"], bool) or payload["schema_version"] != SCHEMA_VERSION:
        raise StandaloneError(f"unsupported manifest schema: {payload['schema_version']}")
    target = f"{payload['platform']}-{payload['arch']}"
    if target not in EXPECTED_TARGETS:
        raise StandaloneError(f"unsupported manifest target: {target}")
    if not isinstance(payload["sha256"], str) or not SHA256_RE.fullmatch(payload["sha256"]):
        raise StandaloneError("manifest sha256 must be 64 lowercase hexadecimal characters")
    if not isinstance(payload["smoke_tests"], list) or not payload["smoke_tests"]:
        raise StandaloneError("manifest smoke_tests must be a non-empty list")
    return payload
