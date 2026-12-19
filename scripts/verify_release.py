"""Verify a published docexec release across GitHub, PyPI, and GHCR."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OWNER = "emmy470"
REPO = "docexec"
GITHUB_API = "https://api.github.com"
PYPI_API = "https://pypi.org/pypi"
PYPI_INTEGRITY = "https://pypi.org/integrity"
GHCR = "https://ghcr.io"
USER_AGENT = "docexec-release-verify"
TARGETS = ("windows-x86_64", "linux-x86_64", "macos-arm64", "macos-x86_64")
SCHEMA_FILES = (
    "docexec/schemas/report-v2.schema.json",
    "docexec/schemas/baseline-v1.schema.json",
    "docexec/schemas/links-v1.schema.json",
)
_CHECKSUM_RE = re.compile(r"^([0-9a-f]{64})  (.+)$")


class VerificationError(RuntimeError):
    """A release does not satisfy the expected publication contract."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise VerificationError(message)


def read_version() -> str:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return str(pyproject["project"]["version"])


def expected_archive_name(version: str, target: str) -> str:
    suffix = "zip" if target.startswith("windows") else "tar.gz"
    return f"docexec-v{version}-{target}.{suffix}"


def expected_assets(version: str) -> set[str]:
    return {
        f"docexec-{version}-py3-none-any.whl",
        f"docexec-{version}.tar.gz",
        *(expected_archive_name(version, target) for target in TARGETS),
        "manifest.json",
        "SHA256SUMS",
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _request(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 60,
) -> tuple[bytes, dict[str, str]]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            return body, response_headers
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise VerificationError(f"HTTP {exc.code} for {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise VerificationError(f"request failed for {url}: {exc.reason}") from exc


def get_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 60,
) -> tuple[Any, dict[str, str]]:
    body, response_headers = _request(url, headers=headers, timeout=timeout)
    try:
        return json.loads(body.decode("utf-8")), response_headers
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError(f"invalid JSON from {url}: {exc}") from exc


def github_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def github_token() -> str | None:
    value = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    return value.strip() if value and value.strip() else None


def parse_checksums(text: str) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        match = _CHECKSUM_RE.fullmatch(line)
        require(match is not None, f"malformed SHA256SUMS line: {line!r}")
        assert match is not None
        checksum, filename = match.groups()
        require(filename not in checksums, f"duplicate SHA256SUMS entry: {filename}")
        checksums[filename] = checksum
    return checksums


def verify_checksums(release_dir: Path, version: str) -> dict[str, str]:
    checksums = parse_checksums((release_dir / "SHA256SUMS").read_text(encoding="utf-8"))
    expected = expected_assets(version) - {"SHA256SUMS"}
    require(
        set(checksums) == expected,
        f"SHA256SUMS entries differ: missing={sorted(expected - set(checksums))} "
        f"unexpected={sorted(set(checksums) - expected)}",
    )
    for filename, checksum in sorted(checksums.items()):
        require(
            sha256_file(release_dir / filename) == checksum,
            f"SHA256 mismatch for {filename}",
        )
    return checksums


def verify_manifest(
    release_dir: Path,
    *,
    version: str,
    commit: str,
    checksums: dict[str, str],
) -> dict[str, Any]:
    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))
    require(isinstance(manifest, dict), "manifest.json must be a JSON object")
    assert isinstance(manifest, dict)
    require(manifest.get("version") == version, "manifest version mismatch")
    require(manifest.get("commit") == commit, "manifest commit mismatch")
    platforms = manifest.get("platforms")
    require(isinstance(platforms, list) and len(platforms) == 4, "manifest must list four targets")
    assert isinstance(platforms, list)
    seen: set[str] = set()
    for item in platforms:
        require(isinstance(item, dict), "manifest platform entry must be an object")
        assert isinstance(item, dict)
        target = f"{item.get('platform')}-{item.get('arch')}"
        require(target in TARGETS, f"unexpected manifest target: {target}")
        require(target not in seen, f"duplicate manifest target: {target}")
        seen.add(target)
        require(item.get("version") == version, f"manifest target version mismatch: {target}")
        require(item.get("commit") == commit, f"manifest target commit mismatch: {target}")
        filename = expected_archive_name(version, target)
        require(item.get("filename") == filename, f"manifest filename mismatch: {target}")
        require(
            item.get("sha256") == checksums.get(filename),
            f"manifest checksum mismatch: {target}",
        )
    require(seen == set(TARGETS), f"manifest targets differ: {sorted(seen)}")
    return manifest


def verify_distribution_contents(release_dir: Path, version: str) -> None:
    wheel = release_dir / f"docexec-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as archive:
        wheel_names = set(archive.namelist())
    for schema in SCHEMA_FILES:
        require(schema in wheel_names, f"wheel is missing {schema}")
    require(
        f"docexec-{version}.dist-info/METADATA" in wheel_names,
        "wheel is missing dist-info metadata",
    )

    sdist = release_dir / f"docexec-{version}.tar.gz"
    with tarfile.open(sdist, "r:gz") as archive:
        sdist_names = {member.name for member in archive.getmembers()}
    require(
        any(name.endswith("/pyproject.toml") for name in sdist_names),
        "sdist is missing pyproject.toml",
    )
    for schema in SCHEMA_FILES:
        require(
            any(name.endswith("/" + schema) for name in sdist_names),
            f"sdist is missing {schema}",
        )

    for target in TARGETS:
        archive_path = release_dir / expected_archive_name(version, target)
        root = f"docexec-v{version}-{target}"
        executable = f"{root}/docexec.exe" if target.startswith("windows") else f"{root}/docexec"
        required = {executable, f"{root}/BUILD-INFO.json", f"{root}/LICENSE"}
        if target.startswith("windows"):
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
            require(required <= names, f"{archive_path.name} is missing {sorted(required - names)}")
        else:
            with tarfile.open(archive_path, "r:gz") as archive:
                members = {member.name: member for member in archive.getmembers()}
            require(
                required <= set(members),
                f"{archive_path.name} is missing {sorted(required - set(members))}",
            )
            require(
                bool(members[executable].mode & 0o111),
                f"{archive_path.name} does not preserve the executable bit",
            )


def download_file(url: str, target: Path, *, token: str | None = None) -> None:
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as handle:
            shutil.copyfileobj(response, handle)
    except urllib.error.HTTPError as exc:
        raise VerificationError(f"download failed (HTTP {exc.code}): {url}") from exc
    except urllib.error.URLError as exc:
        raise VerificationError(f"download failed for {url}: {exc.reason}") from exc


def verify_github_release(
    version: str,
    tag: str,
    assets_dir: Path,
    *,
    token: str | None,
) -> dict[str, Any]:
    payload, _ = get_json(
        f"{GITHUB_API}/repos/{OWNER}/{REPO}/releases/tags/{tag}",
        headers=github_headers(token),
    )
    require(isinstance(payload, dict), "GitHub release response must be an object")
    assert isinstance(payload, dict)
    require(payload.get("tag_name") == tag, f"release tag mismatch: {payload.get('tag_name')}")
    require(payload.get("draft") is False, "release is still a draft")
    require(payload.get("prerelease") is False, "release is marked as a prerelease")
    body = str(payload.get("body") or "")
    require(version in body, "release notes do not mention the version")
    require("https://github.com/emmy470" in body, "release notes are missing the GitHub author")
    require(
        "https://gitee.com/KingSleyF" in body,
        "release notes are missing the Gitee author",
    )
    assets = payload.get("assets")
    require(isinstance(assets, list), "release assets response is not a list")
    assert isinstance(assets, list)
    expected = expected_assets(version)
    names = {
        str(asset.get("name")) for asset in assets if isinstance(asset, dict) and asset.get("name")
    }
    require(
        names == expected,
        f"release assets differ: missing={sorted(expected - names)} "
        f"unexpected={sorted(names - expected)}",
    )
    assets_dir.mkdir(parents=True, exist_ok=True)
    for asset in assets:
        assert isinstance(asset, dict)
        name = str(asset["name"])
        download_file(str(asset["browser_download_url"]), assets_dir / name, token=token)
    return payload


def verify_attestations(release_dir: Path, version: str, token: str | None) -> dict[str, object]:
    require(
        token is not None,
        "GitHub token is required for attestation checks; set GITHUB_TOKEN/GH_TOKEN "
        "or pass --skip-attestations",
    )
    files = sorted(release_dir / name for name in expected_assets(version))
    for path in files:
        digest = sha256_file(path)
        payload, _ = get_json(
            f"{GITHUB_API}/repos/{OWNER}/{REPO}/attestations/sha256:{digest}",
            headers=github_headers(token),
        )
        attestations = (
            payload.get("attestations")
            if isinstance(payload, dict)
            else payload
            if isinstance(payload, list)
            else None
        )
        require(
            isinstance(attestations, list) and bool(attestations),
            f"GitHub attestation is missing for {path.name}",
        )

    gh = shutil.which("gh")
    if gh is not None and token is not None:
        env = os.environ.copy()
        env["GH_TOKEN"] = token
        for path in files:
            completed = subprocess.run(
                [gh, "attestation", "verify", str(path), "--repo", f"{OWNER}/{REPO}"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=120,
                check=False,
            )
            require(
                completed.returncode == 0,
                f"gh attestation verify failed for {path.name}: "
                f"{completed.stderr.strip() or completed.stdout.strip()}",
            )
    return {
        "assets": len(files),
        "api_attestation_present": True,
        "gh_verify": gh is not None,
    }


def verify_pypi_provenance(version: str, filename: str) -> dict[str, object]:
    url = f"{PYPI_INTEGRITY}/{REPO}/{version}/{filename}/provenance"
    payload, _ = get_json(url, headers={"Accept": "application/vnd.pypi.integrity.v1+json"})
    require(isinstance(payload, dict), "PyPI provenance response must be an object")
    assert isinstance(payload, dict)
    require(payload.get("version") == 1, "unexpected PyPI provenance version")
    bundles = payload.get("attestation_bundles")
    require(isinstance(bundles, list) and bool(bundles), "PyPI provenance has no bundles")
    assert isinstance(bundles, list)
    trusted = False
    for bundle in bundles:
        if not isinstance(bundle, dict):
            continue
        publisher = bundle.get("publisher")
        attestations = bundle.get("attestations")
        if (
            isinstance(publisher, dict)
            and publisher.get("kind") == "GitHub"
            and publisher.get("repository") == f"{OWNER}/{REPO}"
            and publisher.get("workflow") == "publish.yml"
            and isinstance(attestations, list)
            and bool(attestations)
        ):
            for attestation in attestations:
                require(
                    isinstance(attestation, dict)
                    and isinstance(attestation.get("envelope"), dict)
                    and bool(attestation["envelope"])
                    and isinstance(attestation.get("verification_material"), dict)
                    and bool(attestation["verification_material"]),
                    f"incomplete PyPI attestation bundle for {filename}",
                )
            trusted = True
    require(trusted, f"PyPI provenance is not from the expected GitHub workflow for {filename}")
    return {"publisher": "GitHub", "workflow": "publish.yml", "bundles": len(bundles)}


def _run(
    argv: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        argv,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    require(
        completed.returncode == 0,
        f"command failed ({completed.returncode}): {' '.join(argv)}\n"
        f"{completed.stdout[-2000:]}\n{completed.stderr[-2000:]}",
    )
    return completed


def verify_pypi_install(version: str, work_dir: Path) -> dict[str, object]:
    venv_dir = work_dir / "pypi-venv"
    _run([sys.executable, "-m", "venv", str(venv_dir)])
    bindir = "Scripts" if os.name == "nt" else "bin"
    python = venv_dir / bindir / ("python.exe" if os.name == "nt" else "python")
    executable = venv_dir / bindir / ("docexec.exe" if os.name == "nt" else "docexec")
    _run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-cache-dir",
            "--index-url",
            "https://pypi.org/simple",
            f"docexec=={version}",
        ],
        timeout=300,
    )
    version_run = _run([str(executable), "--version"], timeout=60)
    require(
        version_run.stdout.strip() == f"docexec {version}",
        f"installed CLI version mismatch: {version_run.stdout.strip()}",
    )
    _run([str(executable), "--help"], timeout=60)
    _run(
        [
            str(executable),
            "check",
            "examples/python-native/README.md",
            "examples/rst-guide/guide.rst",
        ],
        cwd=ROOT,
        timeout=120,
    )
    return {"public_index_install": "passed", "example_check": "passed"}


def verify_pypi(
    version: str,
    checksums: dict[str, str],
    work_dir: Path,
    *,
    run_install: bool,
) -> dict[str, Any]:
    payload, _ = get_json(f"{PYPI_API}/{REPO}/{version}/json")
    require(isinstance(payload, dict), "PyPI response must be an object")
    assert isinstance(payload, dict)
    info = payload.get("info")
    require(isinstance(info, dict), "PyPI info is missing")
    assert isinstance(info, dict)
    require(info.get("version") == version, f"PyPI version mismatch: {info.get('version')}")
    require(info.get("requires_python") == ">=3.11", "PyPI requires_python mismatch")
    urls = payload.get("urls")
    require(isinstance(urls, list), "PyPI file list is missing")
    assert isinstance(urls, list)
    expected = {
        f"docexec-{version}-py3-none-any.whl",
        f"docexec-{version}.tar.gz",
    }
    files: dict[str, str] = {}
    for item in urls:
        require(isinstance(item, dict), "PyPI file entry must be an object")
        assert isinstance(item, dict)
        filename = str(item.get("filename"))
        digests = item.get("digests")
        require(isinstance(digests, dict), f"PyPI digests missing for {filename}")
        assert isinstance(digests, dict)
        sha256 = digests.get("sha256")
        require(
            isinstance(sha256, str) and len(sha256) == 64, f"invalid PyPI sha256 for {filename}"
        )
        require(not item.get("yanked"), f"PyPI file is yanked: {filename}")
        files[filename] = sha256
    require(set(files) == expected, f"PyPI files differ: {sorted(files)}")
    for filename, sha256 in files.items():
        require(
            checksums.get(filename) == sha256,
            f"GitHub release and PyPI digests differ for {filename}",
        )
    provenance = {filename: verify_pypi_provenance(version, filename) for filename in sorted(files)}
    install = verify_pypi_install(version, work_dir) if run_install else {"skipped": True}
    return {"version": version, "files": sorted(files), "provenance": provenance, **install}


def ghcr_token() -> str:
    query = urllib.parse.urlencode(
        {"service": "ghcr.io", "scope": f"repository:{OWNER}/{REPO}:pull"}
    )
    payload, _ = get_json(f"{GHCR}/token?{query}")
    require(isinstance(payload, dict) and payload.get("token"), "GHCR anonymous token failed")
    assert isinstance(payload, dict)
    return str(payload["token"])


def registry_get(
    path: str,
    *,
    token: str,
    accept: str,
) -> tuple[Any, str]:
    payload, headers = get_json(
        f"{GHCR}/v2/{OWNER}/{REPO}/{path}",
        headers={"Authorization": f"Bearer {token}", "Accept": accept},
    )
    return payload, headers.get("docker-content-digest", "")


def verify_ghcr(version: str, commit: str) -> dict[str, Any]:
    token = ghcr_token()
    parts = version.split(".")
    require(len(parts) >= 2, f"unexpected version format: {version}")
    tags = (f"v{version}", f"v{parts[0]}.{parts[1]}", "latest")
    index_accept = (
        "application/vnd.oci.image.index.v1+json, "
        "application/vnd.docker.distribution.manifest.list.v2+json"
    )
    manifest_accept = (
        "application/vnd.oci.image.manifest.v1+json, "
        "application/vnd.docker.distribution.manifest.v2+json"
    )
    digests: dict[str, str] = {}
    payloads: dict[str, dict[str, Any]] = {}
    for tag in tags:
        payload, digest = registry_get(f"manifests/{tag}", token=token, accept=index_accept)
        require(isinstance(payload, dict), f"GHCR index for {tag} is not an object")
        assert isinstance(payload, dict)
        require(bool(digest), f"GHCR index digest missing for {tag}")
        digests[tag] = digest
        payloads[tag] = payload
    require(len(set(digests.values())) == 1, f"GHCR tags do not share one digest: {digests}")

    index = payloads[tags[0]]
    descriptors: dict[str, dict[str, Any]] = {}
    attestation_descriptors: dict[str, dict[str, Any]] = {}
    for item in index.get("manifests", []):
        if not isinstance(item, dict):
            continue
        annotations = item.get("annotations") or {}
        if annotations.get("vnd.docker.reference.type") == "attestation-manifest":
            reference = annotations.get("vnd.docker.reference.digest")
            if isinstance(reference, str):
                attestation_descriptors[reference] = item
            continue
        platform = item.get("platform") or {}
        key = f"{platform.get('os')}/{platform.get('architecture')}"
        if key in {"linux/amd64", "linux/arm64"}:
            descriptors[key] = item
    require(
        set(descriptors) == {"linux/amd64", "linux/arm64"},
        f"GHCR platforms differ: {sorted(descriptors)}",
    )

    labels: dict[str, dict[str, str]] = {}
    for platform, descriptor in sorted(descriptors.items()):
        image_digest = str(descriptor["digest"])
        manifest, child_digest = registry_get(
            f"manifests/{image_digest}",
            token=token,
            accept=manifest_accept,
        )
        require(isinstance(manifest, dict), f"GHCR manifest for {platform} is not an object")
        assert isinstance(manifest, dict)
        require(child_digest == image_digest, f"GHCR manifest digest mismatch for {platform}")
        config_descriptor = manifest.get("config")
        require(isinstance(config_descriptor, dict), f"GHCR config missing for {platform}")
        assert isinstance(config_descriptor, dict)
        config, _ = registry_get(
            f"blobs/{config_descriptor['digest']}",
            token=token,
            accept="application/vnd.oci.image.config.v1+json, application/json",
        )
        require(isinstance(config, dict), f"GHCR config blob invalid for {platform}")
        assert isinstance(config, dict)
        config_labels = (config.get("config") or {}).get("Labels") or {}
        require(
            config_labels.get("org.opencontainers.image.version") in {version, f"v{version}"},
            f"GHCR image version label mismatch for {platform}",
        )
        require(
            config_labels.get("org.opencontainers.image.title") == "docexec",
            f"GHCR image title label mismatch for {platform}",
        )
        require(
            config_labels.get("org.opencontainers.image.revision") == commit,
            f"GHCR image revision label mismatch for {platform}",
        )
        labels[platform] = {
            "version": str(config_labels["org.opencontainers.image.version"]),
            "digest": image_digest,
        }

        attestation_descriptor = attestation_descriptors.get(image_digest)
        require(
            attestation_descriptor is not None, f"GHCR attestation manifest missing for {platform}"
        )
        attestation_manifest, attestation_digest = registry_get(
            f"manifests/{attestation_descriptor['digest']}",
            token=token,
            accept=manifest_accept,
        )
        require(
            isinstance(attestation_manifest, dict),
            f"GHCR attestation manifest invalid for {platform}",
        )
        assert isinstance(attestation_manifest, dict)
        require(
            attestation_digest == attestation_descriptor["digest"],
            f"GHCR attestation digest mismatch for {platform}",
        )
        predicates = {
            (layer.get("annotations") or {}).get("in-toto.io/predicate-type")
            for layer in attestation_manifest.get("layers", [])
            if isinstance(layer, dict)
        }
        require(
            "https://slsa.dev/provenance/v1" in predicates,
            f"GHCR SLSA provenance missing for {platform}",
        )
        require(
            "https://spdx.dev/Document" in predicates,
            f"GHCR SPDX SBOM missing for {platform}",
        )

    return {
        "tags": list(tags),
        "index_digest": digests[tags[0]],
        "platforms": labels,
        "attestations": ["slsa-provenance-v1", "spdx-sbom"],
    }


def git_commit_for_tag(tag: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", f"{tag}^{{commit}}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    require(
        completed.returncode == 0,
        f"cannot resolve release tag {tag}: {completed.stderr.strip()}",
    )
    return completed.stdout.strip()


def verify_release(args: argparse.Namespace) -> dict[str, Any]:
    version = args.version or read_version()
    tag = args.tag or f"v{version}"
    commit = args.commit or git_commit_for_tag(tag)
    token = github_token()
    temporary: tempfile.TemporaryDirectory[str] | None = None
    if args.work_dir is not None:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
    else:
        scratch = ROOT / ".tmp"
        scratch.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix=f"verify-{version}-", dir=scratch)
        work_dir = Path(temporary.name)
    try:
        assets_dir = work_dir / "assets"
        release = verify_github_release(version, tag, assets_dir, token=token)
        checksums = verify_checksums(assets_dir, version)
        verify_manifest(assets_dir, version=version, commit=commit, checksums=checksums)
        verify_distribution_contents(assets_dir, version)
        attestations = (
            None if args.skip_attestations else verify_attestations(assets_dir, version, token)
        )
        pypi = (
            None
            if args.skip_pypi
            else verify_pypi(version, checksums, work_dir, run_install=not args.skip_pypi_install)
        )
        ghcr = None if args.skip_ghcr else verify_ghcr(version, commit)
        return {
            "release": str(release.get("html_url") or ""),
            "version": version,
            "tag": tag,
            "commit": commit,
            "assets": len(expected_assets(version)),
            "checksums_verified": len(checksums),
            "schema_files": list(SCHEMA_FILES),
            "attestations": attestations,
            "pypi": pypi,
            "ghcr": ghcr,
        }
    finally:
        if temporary is not None:
            temporary.cleanup()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify a published docexec release across GitHub, PyPI, and GHCR."
    )
    parser.add_argument("--version", help="Release version (default: pyproject.toml)")
    parser.add_argument("--tag", help="Release tag (default: v<version>)")
    parser.add_argument("--commit", help="Expected source commit (default: tag commit)")
    parser.add_argument("--work-dir", type=Path, help="Persistent verification directory")
    parser.add_argument(
        "--skip-attestations",
        action="store_true",
        help="Skip GitHub artifact attestation checks (for older releases)",
    )
    parser.add_argument("--skip-pypi", action="store_true", help="Skip PyPI checks")
    parser.add_argument(
        "--skip-pypi-install",
        action="store_true",
        help="Check PyPI metadata/provenance without a fresh-venv install",
    )
    parser.add_argument("--skip-ghcr", action="store_true", help="Skip GHCR checks")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = verify_release(args)
    except (VerificationError, OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        print(f"release verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
