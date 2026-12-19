import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest
import scripts.verify_release as verify_release
from scripts.verify_release import (
    SCHEMA_FILES,
    TARGETS,
    VerificationError,
    expected_archive_name,
    expected_assets,
    parse_checksums,
    verify_checksums,
    verify_distribution_contents,
    verify_manifest,
    verify_pypi_provenance,
)


def write_dummy_release_files(directory: Path, version: str, *, corrupt: str | None = None) -> str:
    lines = []
    for name in sorted(expected_assets(version) - {"SHA256SUMS"}):
        data = f"content:{name}\n".encode()
        (directory / name).write_bytes(data)
        checksum = hashlib.sha256(data).hexdigest()
        if name == corrupt:
            checksum = "0" * 64
        lines.append(f"{checksum}  {name}")
    text = "\n".join(lines) + "\n"
    (directory / "SHA256SUMS").write_text(text, encoding="utf-8")
    return text


def test_expected_assets_and_archive_names() -> None:
    assets = expected_assets("1.0.0")

    assert len(assets) == 8
    assert "docexec-1.0.0-py3-none-any.whl" in assets
    assert "docexec-1.0.0.tar.gz" in assets
    assert "docexec-v1.0.0-windows-x86_64.zip" in assets
    assert expected_archive_name("1.0.0", "macos-arm64") == "docexec-v1.0.0-macos-arm64.tar.gz"


def test_parse_checksums_rejects_duplicates_and_malformed_lines() -> None:
    line = "a" * 64 + "  file.bin\n"
    assert parse_checksums(line) == {"file.bin": "a" * 64}
    with pytest.raises(VerificationError, match="duplicate"):
        parse_checksums(line + line)
    with pytest.raises(VerificationError, match="malformed"):
        parse_checksums("not-a-checksum  file.bin\n")


def test_verify_checksums_accepts_expected_release_and_rejects_mismatch(tmp_path: Path) -> None:
    write_dummy_release_files(tmp_path, "1.0.0")
    checksums = verify_checksums(tmp_path, "1.0.0")
    assert len(checksums) == 7

    write_dummy_release_files(tmp_path, "1.0.0", corrupt="manifest.json")
    with pytest.raises(VerificationError, match="SHA256 mismatch"):
        verify_checksums(tmp_path, "1.0.0")


def test_verify_manifest_checks_targets_commit_and_checksums(tmp_path: Path) -> None:
    version = "1.0.0"
    commit = "a" * 40
    checksums: dict[str, str] = {}
    platforms: list[dict[str, str]] = []
    for index, target in enumerate(TARGETS):
        platform, arch = target.split("-", maxsplit=1)
        filename = expected_archive_name(version, target)
        checksum = f"{index + 1:064x}"
        checksums[filename] = checksum
        platforms.append(
            {
                "platform": platform,
                "arch": arch,
                "version": version,
                "commit": commit,
                "filename": filename,
                "sha256": checksum,
            }
        )
    manifest = {"version": version, "commit": commit, "platforms": platforms}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    verified = verify_manifest(tmp_path, version=version, commit=commit, checksums=checksums)
    assert verified["commit"] == commit

    with pytest.raises(VerificationError, match="commit mismatch"):
        verify_manifest(tmp_path, version=version, commit="b" * 40, checksums=checksums)

    checksums[platforms[0]["filename"]] = "f" * 64
    with pytest.raises(VerificationError, match="checksum mismatch"):
        verify_manifest(tmp_path, version=version, commit=commit, checksums=checksums)


def _build_fake_distributions(directory: Path, version: str, *, omit_schema: str = "") -> None:
    wheel = directory / f"docexec-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(f"docexec-{version}.dist-info/METADATA", "Name: docexec\n")
        for schema in SCHEMA_FILES:
            if schema != omit_schema:
                archive.writestr(schema, "{}")

    sdist = directory / f"docexec-{version}.tar.gz"
    root = f"docexec-{version}"
    with tarfile.open(sdist, "w:gz") as archive:
        for name, data in [(f"{root}/pyproject.toml", b"[project]\n")] + [
            (f"{root}/src/{schema}", b"{}") for schema in SCHEMA_FILES if schema != omit_schema
        ]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))

    for target in TARGETS:
        archive_path = directory / expected_archive_name(version, target)
        top = f"docexec-v{version}-{target}"
        executable = f"{top}/{'docexec.exe' if target.startswith('windows') else 'docexec'}"
        files = {
            executable: b"exe",
            f"{top}/BUILD-INFO.json": b"{}",
            f"{top}/LICENSE": b"MIT",
        }
        if target.startswith("windows"):
            with zipfile.ZipFile(archive_path, "w") as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
        else:
            with tarfile.open(archive_path, "w:gz") as archive:
                for name, data in files.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mode = 0o755 if name == executable else 0o644
                    archive.addfile(info, io.BytesIO(data))


def test_verify_distribution_contents_checks_schemas_and_archives(tmp_path: Path) -> None:
    _build_fake_distributions(tmp_path, "1.0.0")
    verify_distribution_contents(tmp_path, "1.0.0")

    _build_fake_distributions(tmp_path, "1.1.0", omit_schema=SCHEMA_FILES[0])
    with pytest.raises(VerificationError, match="wheel is missing"):
        verify_distribution_contents(tmp_path, "1.1.0")


def test_verify_pypi_provenance_requires_expected_publisher(monkeypatch) -> None:
    def payload(workflow: str) -> tuple[dict[str, Any], dict[str, str]]:
        return (
            {
                "version": 1,
                "attestation_bundles": [
                    {
                        "publisher": {
                            "kind": "GitHub",
                            "repository": "emmy470/docexec",
                            "workflow": workflow,
                        },
                        "attestations": [
                            {
                                "envelope": {"signature": "x", "statement": "y"},
                                "verification_material": {"certificate": "z"},
                            }
                        ],
                    }
                ],
            },
            {},
        )

    monkeypatch.setattr(verify_release, "get_json", lambda *args, **kwargs: payload("publish.yml"))
    result = verify_pypi_provenance("1.0.0", "docexec-1.0.0-py3-none-any.whl")
    assert result["workflow"] == "publish.yml"

    monkeypatch.setattr(verify_release, "get_json", lambda *args, **kwargs: payload("other.yml"))
    with pytest.raises(VerificationError, match="not from the expected GitHub workflow"):
        verify_pypi_provenance("1.0.0", "docexec-1.0.0-py3-none-any.whl")
