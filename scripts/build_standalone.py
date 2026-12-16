"""Build and verify a native one-dir docexec standalone artifact."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

try:
    from scripts.standalone_common import (
        SCHEMA_VERSION,
        SUPPORTED_ARCHES,
        SUPPORTED_PLATFORMS,
        StandaloneError,
        TargetSpec,
        archive_filename,
        artifact_stem,
        normalize_arch,
        read_project_version,
        sha256_file,
        target_spec,
        validate_manifest_fields,
    )
except ModuleNotFoundError:
    from standalone_common import (  # type: ignore[no-redef]
        SCHEMA_VERSION,
        SUPPORTED_ARCHES,
        SUPPORTED_PLATFORMS,
        StandaloneError,
        TargetSpec,
        archive_filename,
        artifact_stem,
        normalize_arch,
        read_project_version,
        sha256_file,
        target_spec,
        validate_manifest_fields,
    )

ROOT = Path(__file__).resolve().parents[1]
SMOKE_TESTS = [
    "version-without-python-path",
    "help-without-python-path",
    "synthetic-check",
    "python-native-example",
    "rst-example",
    "archive-round-trip",
]
EXCLUDED_MODULES = (
    "mypy",
    "mypy_extensions",
    "pydantic.mypy",
    "pydantic.v1.mypy",
    "pytest",
    "_pytest",
    "pytest_cov",
    "twine",
)


def host_platform() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "darwin":
        return "macos"
    raise StandaloneError(f"unsupported host platform: {sys.platform}")


def build_commit(root: Path) -> str:
    try:
        process = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        process = None
    if process is not None and process.returncode == 0 and process.stdout.strip():
        return process.stdout.strip()
    for name in ("DOEXEC_BUILD_COMMIT", "GITHUB_SHA"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    raise StandaloneError("cannot determine the source commit")


def utc_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def run_process(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: int = 180,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def command_output(process: subprocess.CompletedProcess[str]) -> str:
    return f"{process.stdout}\n{process.stderr}".strip()


def require_success(
    process: subprocess.CompletedProcess[str],
    *,
    context: str,
) -> None:
    if process.returncode != 0:
        output = command_output(process)
        raise StandaloneError(f"{context} failed with exit code {process.returncode}\n{output}")


def load_json_report(
    process: subprocess.CompletedProcess[str],
    *,
    context: str,
) -> dict[str, object]:
    require_success(process, context=context)
    try:
        payload = json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise StandaloneError(f"{context} did not return a JSON report: {exc}") from exc
    if not isinstance(payload, dict):
        raise StandaloneError(f"{context} returned a non-object JSON report")
    return payload


def assert_report(
    process: subprocess.CompletedProcess[str],
    *,
    context: str,
    passed: int,
) -> None:
    payload = load_json_report(process, context=context)
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        raise StandaloneError(f"{context} report has no summary")
    if summary.get("pass") != passed or summary.get("fail") != 0 or summary.get("error") != 0:
        raise StandaloneError(f"{context} returned an unexpected summary: {summary}")
    blocks = payload.get("blocks")
    if not isinstance(blocks, list) or len(blocks) != passed:
        raise StandaloneError(f"{context} returned an unexpected block list")
    for block in blocks:
        if not isinstance(block, dict):
            raise StandaloneError(f"{context} returned a malformed block")
        if block.get("status") != "pass":
            raise StandaloneError(f"{context} did not pass every block: {block}")
        if not isinstance(block.get("line"), int) or not isinstance(
            block.get("code_start_line"), int
        ):
            raise StandaloneError(f"{context} lost source line numbers: {block}")


def minimal_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment["PATH"] = ""
    environment.pop("PYTHONHOME", None)
    environment.pop("PYTHONPATH", None)
    return environment


def python_environment() -> dict[str, str]:
    environment = os.environ.copy()
    interpreter_dir = str(Path(sys.executable).resolve().parent)
    environment["PATH"] = interpreter_dir + os.pathsep + environment.get("PATH", "")
    environment.pop("PYTHONHOME", None)
    environment.pop("PYTHONPATH", None)
    return environment


def verify_launch(executable: Path, *, cwd: Path, version: str) -> None:
    environment = minimal_environment()
    version_process = run_process(
        [str(executable), "--version"],
        cwd=cwd,
        env=environment,
        timeout=60,
    )
    require_success(version_process, context="standalone --version")
    actual = version_process.stdout.strip()
    if actual != f"docexec {version}":
        raise StandaloneError(f"unexpected standalone version: {actual!r}")

    help_process = run_process(
        [str(executable), "--help"],
        cwd=cwd,
        env=environment,
        timeout=60,
    )
    require_success(help_process, context="standalone --help")
    if "Usage" not in command_output(help_process):
        raise StandaloneError("standalone --help did not print usage information")


def verify_examples(executable: Path, *, root: Path) -> None:
    python_process = run_process(
        [
            str(executable),
            "check",
            "examples/python-native/README.md",
            "--format",
            "json",
        ],
        cwd=root,
        env=python_environment(),
    )
    assert_report(python_process, context="python-native example", passed=2)

    rst_process = run_process(
        [
            str(executable),
            "check",
            "examples/rst-guide/guide.rst",
            "--format",
            "json",
        ],
        cwd=root,
        env=python_environment(),
    )
    assert_report(rst_process, context="RST example", passed=1)


def write_synthetic_smoke(path: Path, target: str) -> None:
    if target == "windows-x86_64":
        document = (
            "# Standalone smoke\n\n"
            '<!-- docexec: stdout-contains "standalone-smoke" -->\n'
            "```powershell\n"
            'Write-Output "standalone-smoke"\n'
            "```\n"
        )
    else:
        document = (
            "# Standalone smoke\n\n"
            '<!-- docexec: stdout-contains "standalone-smoke" -->\n'
            "```bash\n"
            "printf 'standalone-smoke\\n'\n"
            "```\n"
        )
    path.write_text(document, encoding="utf-8")


def verify_synthetic_check(executable: Path, *, smoke_dir: Path, target: str) -> None:
    smoke_dir.mkdir(parents=True, exist_ok=True)
    document = smoke_dir / "smoke.md"
    write_synthetic_smoke(document, target)
    process = run_process(
        [str(executable), "check", "smoke.md", "--format", "json"],
        cwd=smoke_dir,
        env=os.environ.copy(),
    )
    payload = load_json_report(process, context="synthetic standalone check")
    summary = payload.get("summary")
    blocks = payload.get("blocks")
    if not isinstance(summary, dict) or summary.get("pass") != 1 or summary.get("fail") != 0:
        raise StandaloneError(f"synthetic standalone check failed: {summary}")
    if not isinstance(blocks, list) or len(blocks) != 1:
        raise StandaloneError("synthetic standalone check returned an unexpected block list")
    block = blocks[0]
    if not isinstance(block, dict) or block.get("status") != "pass":
        raise StandaloneError(f"synthetic standalone check failed: {block}")
    if block.get("file") != "smoke.md":
        raise StandaloneError(f"synthetic standalone check lost its file path: {block}")
    if not isinstance(block.get("line"), int) or not isinstance(block.get("code_start_line"), int):
        raise StandaloneError(f"synthetic standalone check lost source line numbers: {block}")
    stdout = block.get("stdout")
    if not isinstance(stdout, str) or "standalone-smoke" not in stdout:
        raise StandaloneError(f"synthetic standalone check captured unexpected stdout: {stdout!r}")


def create_archive(
    *,
    version: str,
    spec: TargetSpec,
    bundle: Path,
    output_dir: Path,
) -> Path:
    stem = artifact_stem(version, spec.target)
    archive = output_dir / archive_filename(version, spec)
    archive.unlink(missing_ok=True)
    created = shutil.make_archive(
        str(output_dir / stem),
        spec.archive_format,
        root_dir=bundle.parent,
        base_dir=bundle.name,
    )
    created_path = Path(created)
    if created_path != archive:
        raise StandaloneError(f"archive name mismatch: expected {archive}, got {created_path}")
    return archive


def verify_archive_round_trip(
    *,
    archive: Path,
    bundle_name: str,
    spec: TargetSpec,
    version: str,
    extract_dir: Path,
) -> None:
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True)
    shutil.unpack_archive(str(archive), str(extract_dir))
    executable = extract_dir / bundle_name / spec.executable
    if not executable.is_file():
        raise StandaloneError(f"archive does not contain {spec.executable}")
    verify_launch(executable, cwd=extract_dir, version=version)


def build(args: argparse.Namespace) -> Path:
    root = ROOT.resolve()
    actual_platform = host_platform()
    actual_arch = normalize_arch(platform.machine())
    if args.platform != actual_platform or args.arch != actual_arch:
        raise StandaloneError(
            "native build required: "
            f"requested {args.platform}-{args.arch}, host is {actual_platform}-{actual_arch}"
        )

    spec = target_spec(args.platform, args.arch)
    version = read_project_version(root)
    commit = args.commit or build_commit(root)
    built_at = utc_timestamp()

    build_root = args.build_dir.resolve()
    target_build = build_root / spec.target
    if target_build.exists():
        shutil.rmtree(target_build)
    target_build.mkdir(parents=True)
    raw_dist = target_build / "dist"
    work_dir = target_build / "work"
    spec_dir = target_build / "spec"
    temp_dir = target_build / "tmp"
    for directory in (raw_dist, work_dir, spec_dir, temp_dir):
        directory.mkdir(parents=True, exist_ok=True)

    environment = os.environ.copy()
    environment["PYINSTALLER_CONFIG_DIR"] = str(target_build / "pyinstaller-cache")
    for name in ("TMPDIR", "TEMP", "TMP"):
        environment[name] = str(temp_dir)

    pyinstaller = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--console",
        "--name",
        "docexec",
        "--paths",
        str(root / "src"),
        "--distpath",
        str(raw_dist),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--log-level",
        "WARN",
    ]
    for module in EXCLUDED_MODULES:
        pyinstaller.extend(["--exclude-module", module])
    pyinstaller.append(str(root / "scripts" / "standalone_entry.py"))
    process = run_process(
        pyinstaller,
        cwd=root,
        env=environment,
        timeout=900,
    )
    if process.returncode != 0:
        raise StandaloneError(f"PyInstaller failed\n{command_output(process)}")

    raw_bundle = raw_dist / "docexec"
    if not raw_bundle.is_dir():
        raise StandaloneError(f"PyInstaller did not create {raw_bundle}")
    bundle_name = artifact_stem(version, spec.target)
    bundle = raw_dist / bundle_name
    raw_bundle.rename(bundle)

    executable = bundle / spec.executable
    if not executable.is_file():
        raise StandaloneError(f"standalone executable is missing: {executable}")
    shutil.copy2(root / "LICENSE", bundle / "LICENSE")
    write_json(
        bundle / "BUILD-INFO.json",
        {
            "schema_version": SCHEMA_VERSION,
            "version": version,
            "commit": commit,
            "platform": spec.platform,
            "arch": spec.arch,
            "python": platform.python_version(),
            "built_at": built_at,
            "executable": spec.executable,
            "executable_sha256": sha256_file(executable),
        },
    )

    verify_launch(executable, cwd=root, version=version)
    verify_synthetic_check(executable, smoke_dir=target_build / "smoke", target=spec.target)
    verify_examples(executable, root=root)

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = create_archive(
        version=version,
        spec=spec,
        bundle=bundle,
        output_dir=output_dir,
    )
    verify_archive_round_trip(
        archive=archive,
        bundle_name=bundle_name,
        spec=spec,
        version=version,
        extract_dir=target_build / "archive-smoke",
    )

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "version": version,
        "commit": commit,
        "platform": spec.platform,
        "arch": spec.arch,
        "python": platform.python_version(),
        "built_at": built_at,
        "filename": archive.name,
        "sha256": sha256_file(archive),
        "size_bytes": archive.stat().st_size,
        "executable": spec.executable,
        "bundle_root": bundle_name,
        "archive_format": spec.archive_format,
        "smoke_tests": SMOKE_TESTS,
    }
    validate_manifest_fields(manifest)
    write_json(output_dir / f"manifest-{spec.target}.json", manifest)
    return archive


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=SUPPORTED_PLATFORMS)
    parser.add_argument("--arch", required=True, choices=SUPPORTED_ARCHES)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "dist" / "standalone",
        help="Directory for archives and platform manifests.",
    )
    parser.add_argument(
        "--build-dir",
        type=Path,
        default=ROOT / "build" / "standalone",
        help="Directory for PyInstaller work and extraction smoke tests.",
    )
    parser.add_argument("--commit", help="Override the commit recorded in the manifest.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        archive = build(parse_args(argv))
    except (StandaloneError, OSError, subprocess.SubprocessError) as exc:
        print(f"standalone build failed: {exc}", file=sys.stderr)
        return 2
    print(archive)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
