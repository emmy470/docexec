import json
from pathlib import Path

import pytest
from scripts.merge_release_assets import merge_release_assets
from scripts.standalone_common import (
    TARGET_SPECS,
    StandaloneError,
    archive_filename,
    normalize_arch,
    sha256_file,
)


def write_platform_fixture(
    standalone_dir: Path,
    *,
    version: str,
    platform: str,
    arch: str,
) -> Path:
    spec = TARGET_SPECS[(platform, arch)]
    filename = archive_filename(version, spec)
    archive = standalone_dir / filename
    archive.write_bytes(f"{spec.target}\n".encode())
    manifest = {
        "schema_version": 1,
        "version": version,
        "commit": "a" * 40,
        "platform": platform,
        "arch": arch,
        "python": "3.11.16",
        "built_at": "2026-12-16T00:00:00Z",
        "filename": filename,
        "sha256": sha256_file(archive),
        "size_bytes": archive.stat().st_size,
        "executable": spec.executable,
        "bundle_root": filename.removesuffix(spec.extension),
        "archive_format": spec.archive_format,
        "smoke_tests": ["version", "help", "synthetic-check"],
    }
    path = standalone_dir / f"manifest-{spec.target}.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def write_python_dist(python_dist: Path, *, version: str) -> None:
    python_dist.mkdir()
    (python_dist / f"docexec-{version}-py3-none-any.whl").write_bytes(b"wheel")
    (python_dist / f"docexec-{version}.tar.gz").write_bytes(b"sdist")


def write_all_platform_fixtures(standalone_dir: Path, *, version: str) -> list[Path]:
    return [
        write_platform_fixture(
            standalone_dir,
            version=version,
            platform=platform,
            arch=arch,
        )
        for platform, arch in (
            ("windows", "x86_64"),
            ("linux", "x86_64"),
            ("macos", "arm64"),
            ("macos", "x86_64"),
        )
    ]


def test_archive_names_are_stable() -> None:
    assert archive_filename("0.3.0", TARGET_SPECS[("windows", "x86_64")]) == (
        "docexec-v0.3.0-windows-x86_64.zip"
    )
    assert archive_filename("0.3.0", TARGET_SPECS[("linux", "x86_64")]) == (
        "docexec-v0.3.0-linux-x86_64.tar.gz"
    )
    assert archive_filename("0.3.0", TARGET_SPECS[("macos", "arm64")]) == (
        "docexec-v0.3.0-macos-arm64.tar.gz"
    )
    assert archive_filename("0.3.0", TARGET_SPECS[("macos", "x86_64")]) == (
        "docexec-v0.3.0-macos-x86_64.tar.gz"
    )


def test_architectures_are_normalized() -> None:
    assert normalize_arch("AMD64") == "x86_64"
    assert normalize_arch("x64") == "x86_64"
    assert normalize_arch("aarch64") == "arm64"
    assert normalize_arch("arm64") == "arm64"
    with pytest.raises(StandaloneError):
        normalize_arch("riscv64")


def test_release_merge_requires_all_four_platforms(tmp_path: Path) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    for platform, arch in (
        ("windows", "x86_64"),
        ("linux", "x86_64"),
        ("macos", "arm64"),
    ):
        write_platform_fixture(
            standalone_dir,
            version="0.3.0",
            platform=platform,
            arch=arch,
        )

    with pytest.raises(StandaloneError, match="expected 4"):
        merge_release_assets(
            version="0.3.0",
            standalone_dir=standalone_dir,
            output_dir=tmp_path / "release",
        )


def test_release_merge_writes_manifest_and_checksums(tmp_path: Path) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    for platform, arch in (
        ("windows", "x86_64"),
        ("linux", "x86_64"),
        ("macos", "arm64"),
        ("macos", "x86_64"),
    ):
        write_platform_fixture(
            standalone_dir,
            version="0.3.0",
            platform=platform,
            arch=arch,
        )
    python_dist = tmp_path / "python"
    write_python_dist(python_dist, version="0.3.0")
    output_dir = tmp_path / "release"

    manifest_path = merge_release_assets(
        version="0.3.0",
        standalone_dir=standalone_dir,
        output_dir=output_dir,
        python_dist=python_dist,
        generated_at="2026-12-16T00:00:00Z",
    )

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["version"] == "0.3.0"
    assert payload["commit"] == "a" * 40
    assert [entry["platform"] for entry in payload["platforms"]] == [
        "windows",
        "linux",
        "macos",
        "macos",
    ]
    assert [entry["arch"] for entry in payload["platforms"]] == [
        "x86_64",
        "x86_64",
        "arm64",
        "x86_64",
    ]
    assert len(payload["python_artifacts"]) == 2

    checksum_lines = (output_dir / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    assert len(checksum_lines) == 7
    for line in checksum_lines:
        checksum, filename = line.split("  ", maxsplit=1)
        assert checksum == sha256_file(output_dir / filename)
    assert {line.split("  ", 1)[1] for line in checksum_lines} == {
        "docexec-v0.3.0-windows-x86_64.zip",
        "docexec-v0.3.0-linux-x86_64.tar.gz",
        "docexec-v0.3.0-macos-arm64.tar.gz",
        "docexec-v0.3.0-macos-x86_64.tar.gz",
        "docexec-0.3.0-py3-none-any.whl",
        "docexec-0.3.0.tar.gz",
        "manifest.json",
    }


def test_release_merge_detects_archive_tampering(tmp_path: Path) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    for platform, arch in (
        ("windows", "x86_64"),
        ("linux", "x86_64"),
        ("macos", "arm64"),
        ("macos", "x86_64"),
    ):
        write_platform_fixture(
            standalone_dir,
            version="0.3.0",
            platform=platform,
            arch=arch,
        )
    archive = standalone_dir / "docexec-v0.3.0-linux-x86_64.tar.gz"
    archive.write_bytes(b"tampered")

    with pytest.raises(StandaloneError, match="checksum mismatch"):
        merge_release_assets(
            version="0.3.0",
            standalone_dir=standalone_dir,
            output_dir=tmp_path / "release",
        )


def test_release_merge_refuses_unexpected_output_without_deleting(tmp_path: Path) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    write_all_platform_fixtures(standalone_dir, version="0.3.0")
    python_dist = tmp_path / "python"
    write_python_dist(python_dist, version="0.3.0")
    output_dir = tmp_path / "release"
    output_dir.mkdir()
    keep = output_dir / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    expected_archive = output_dir / "docexec-v0.3.0-linux-x86_64.tar.gz"
    expected_archive.write_bytes(b"old")

    with pytest.raises(StandaloneError, match="unexpected file"):
        merge_release_assets(
            version="0.3.0",
            standalone_dir=standalone_dir,
            output_dir=output_dir,
            python_dist=python_dist,
        )

    assert keep.read_text(encoding="utf-8") == "keep"
    assert expected_archive.read_bytes() == b"old"


def test_release_merge_rejects_boolean_manifest_fields(tmp_path: Path) -> None:
    standalone_dir = tmp_path / "standalone"
    standalone_dir.mkdir()
    paths = write_all_platform_fixtures(standalone_dir, version="0.3.0")
    payload = json.loads(paths[0].read_text(encoding="utf-8"))
    payload["schema_version"] = True
    paths[0].write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(StandaloneError, match="unsupported manifest schema"):
        merge_release_assets(
            version="0.3.0",
            standalone_dir=standalone_dir,
            output_dir=tmp_path / "release",
        )
