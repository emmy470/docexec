"""Merge native standalone manifests and Python distributions into a release."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

try:
    from scripts.standalone_common import (
        EXPECTED_TARGETS,
        SCHEMA_VERSION,
        StandaloneError,
        archive_filename,
        read_project_version,
        sha256_file,
        target_spec,
        validate_manifest_fields,
    )
except ModuleNotFoundError:
    from standalone_common import (  # type: ignore[no-redef]
        EXPECTED_TARGETS,
        SCHEMA_VERSION,
        StandaloneError,
        archive_filename,
        read_project_version,
        sha256_file,
        target_spec,
        validate_manifest_fields,
    )

ROOT = Path(__file__).resolve().parents[1]
TARGET_ORDER = {
    "windows-x86_64": 0,
    "linux-x86_64": 1,
    "macos-arm64": 2,
    "macos-x86_64": 3,
}


def utc_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StandaloneError(f"invalid JSON in {path}: {exc}") from exc


def validate_platform_manifest(
    payload: object,
    *,
    version: str,
    standalone_dir: Path,
) -> dict[str, object]:
    manifest = validate_manifest_fields(payload)
    platform = manifest["platform"]
    arch = manifest["arch"]
    if not isinstance(platform, str) or not isinstance(arch, str):
        raise StandaloneError("manifest platform and arch must be strings")
    spec = target_spec(platform, arch)
    expected_filename = archive_filename(version, spec)
    if not isinstance(manifest["version"], str) or manifest["version"] != version:
        raise StandaloneError(
            f"{spec.target} has version {manifest['version']}, expected {version}"
        )
    if manifest["filename"] != expected_filename:
        raise StandaloneError(
            f"{spec.target} has filename {manifest['filename']}, expected {expected_filename}"
        )
    if manifest["executable"] != spec.executable:
        raise StandaloneError(
            f"{spec.target} has executable {manifest['executable']}, expected {spec.executable}"
        )
    for field in ("commit", "python", "built_at", "bundle_root"):
        if not isinstance(manifest[field], str) or not manifest[field]:
            raise StandaloneError(f"{spec.target} manifest has an invalid {field}")
    for field in ("size_bytes",):
        value = manifest[field]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise StandaloneError(f"{spec.target} manifest has an invalid {field}")
    archive = standalone_dir / expected_filename
    if not archive.is_file():
        raise StandaloneError(f"missing standalone archive: {archive}")
    actual_hash = sha256_file(archive)
    if manifest["sha256"] != actual_hash:
        raise StandaloneError(f"checksum mismatch for {archive.name}")
    if manifest["size_bytes"] != archive.stat().st_size:
        raise StandaloneError(f"size mismatch for {archive.name}")
    return manifest


def load_platform_manifests(
    standalone_dir: Path,
    *,
    version: str,
) -> list[dict[str, object]]:
    paths = sorted(standalone_dir.glob("manifest-*.json"))
    if len(paths) != len(EXPECTED_TARGETS):
        raise StandaloneError(
            f"expected {len(EXPECTED_TARGETS)} platform manifests, found {len(paths)}"
        )
    manifests: dict[str, dict[str, object]] = {}
    for path in paths:
        manifest = validate_platform_manifest(
            load_json(path),
            version=version,
            standalone_dir=standalone_dir,
        )
        target = f"{manifest['platform']}-{manifest['arch']}"
        if target in manifests:
            raise StandaloneError(f"duplicate platform manifest: {target}")
        manifests[target] = manifest
    if set(manifests) != EXPECTED_TARGETS:
        missing = EXPECTED_TARGETS - manifests.keys()
        extra = manifests.keys() - EXPECTED_TARGETS
        raise StandaloneError(
            f"platform manifest set mismatch; missing={sorted(missing)}, extra={sorted(extra)}"
        )
    commits = {str(manifest["commit"]) for manifest in manifests.values()}
    if len(commits) != 1:
        raise StandaloneError(f"standalone builds used different commits: {sorted(commits)}")
    return sorted(
        manifests.values(),
        key=lambda item: TARGET_ORDER[str(item["platform"]) + "-" + str(item["arch"])],
    )


def prepare_output(output_dir: Path, *, expected: set[str]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = list(output_dir.iterdir())
    for child in entries:
        if child.is_dir() and not child.is_symlink():
            raise StandaloneError(f"release output contains an unexpected directory: {child}")
        if child.name not in expected:
            raise StandaloneError(f"release output contains an unexpected file: {child}")
    for child in entries:
        child.unlink()


def python_artifacts(python_dist: Path, *, version: str) -> list[dict[str, object]]:
    filenames = [
        f"docexec-{version}-py3-none-any.whl",
        f"docexec-{version}.tar.gz",
    ]
    artifacts: list[dict[str, object]] = []
    for filename in filenames:
        path = python_dist / filename
        if not path.is_file():
            raise StandaloneError(f"missing Python distribution: {path}")
        artifacts.append(
            {
                "filename": filename,
                "sha256": sha256_file(path),
                "size_bytes": path.stat().st_size,
            }
        )
    return artifacts


def merge_release_assets(
    *,
    version: str,
    standalone_dir: Path,
    output_dir: Path,
    python_dist: Path | None = None,
    generated_at: str | None = None,
) -> Path:
    manifests = load_platform_manifests(standalone_dir, version=version)
    python_files = python_artifacts(python_dist, version=version) if python_dist else []
    expected_names = {str(manifest["filename"]) for manifest in manifests}
    expected_names.update(str(artifact["filename"]) for artifact in python_files)
    expected_names.update({"manifest.json", "SHA256SUMS"})
    prepare_output(output_dir, expected=expected_names)

    for manifest in manifests:
        filename = str(manifest["filename"])
        shutil.copy2(standalone_dir / filename, output_dir / filename)

    if python_dist:
        for artifact in python_files:
            filename = str(artifact["filename"])
            shutil.copy2(python_dist / filename, output_dir / filename)

    commit = str(manifests[0]["commit"])
    release_manifest = {
        "schema_version": SCHEMA_VERSION,
        "version": version,
        "commit": commit,
        "generated_at": generated_at or utc_timestamp(),
        "platforms": manifests,
        "python_artifacts": python_files,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(release_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    checksum_files = sorted(
        (path for path in output_dir.iterdir() if path.is_file() and path.name != "SHA256SUMS"),
        key=lambda path: path.name,
    )
    checksum_lines = [f"{sha256_file(path)}  {path.name}" for path in checksum_files]
    (output_dir / "SHA256SUMS").write_text(
        "\n".join(checksum_lines) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--standalone-dir",
        type=Path,
        default=ROOT / "dist" / "standalone",
    )
    parser.add_argument("--python-dist", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "dist" / "release",
    )
    parser.add_argument("--version", help="Expected release version.")
    parser.add_argument("--generated-at", help="Override the manifest generation timestamp.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        version = args.version or read_project_version(ROOT)
        manifest = merge_release_assets(
            version=version,
            standalone_dir=args.standalone_dir,
            output_dir=args.output_dir,
            python_dist=args.python_dist,
            generated_at=args.generated_at,
        )
    except (StandaloneError, OSError) as exc:
        print(f"release merge failed: {exc}", file=sys.stderr)
        return 2
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
