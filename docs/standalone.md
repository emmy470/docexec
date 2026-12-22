# Standalone programs

The 1.x line publishes native one-dir builds for four targets. Each archive
bundles the CPython runtime and docexec's Python dependencies, so launching
docexec does not require a separately installed Python interpreter.

## Targets

| Release target | Runner used for the build | Artifact |
| --- | --- | --- |
| Windows x86_64 | `windows-latest` | `docexec-v1.0.2-windows-x86_64.zip` |
| Linux x86_64 | `ubuntu-latest` | `docexec-v1.0.2-linux-x86_64.tar.gz` |
| macOS arm64 | `macos-15` | `docexec-v1.0.2-macos-arm64.tar.gz` |
| macOS x86_64 | `macos-15-intel` | `docexec-v1.0.2-macos-x86_64.tar.gz` |

Every artifact is built on a native runner with the architecture named in its
filename. The project does not publish cross-compiled artifacts as native
platform builds.

## Release contents

A GitHub Release contains:

- four platform archives;
- `manifest.json`, which combines the four platform manifests;
- `SHA256SUMS` for the archives, Python distributions, and release manifest;
- the pure-Python wheel and source distribution.

Each platform archive contains a top-level directory such as
`docexec-v1.0.2-linux-x86_64/`, the `docexec` executable (`docexec.exe` on
Windows), the PyInstaller `_internal/` directory, `BUILD-INFO.json`, and the
MIT license.

## Verify before running

The standalone artifacts are **unsigned**. There is no Windows Authenticode
signature, Apple Developer ID signature, or Apple notarization. Windows
SmartScreen and macOS Gatekeeper may therefore warn about or reject the
program. Do not treat the presence of a release asset as proof that the
operating system trusts it.

Download the release assets together, then verify them from the directory that
contains the archives.

On Linux:

```text
sha256sum -c SHA256SUMS
```

On macOS:

```text
shasum -a 256 -c SHA256SUMS
```

On Windows PowerShell:

```text
Get-Content SHA256SUMS | ForEach-Object {
  $hash, $name = $_ -split '\s+', 2
  $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash.ToLowerInvariant()
  if ($actual -ne $hash) { throw "checksum mismatch: $name" }
}
```

`SHA256SUMS` detects a corrupted or replaced file only when the expected
checksum is obtained through a trusted channel. It is not a signature.

Every GitHub Release asset also carries a GitHub keyless build provenance
attestation. With the GitHub CLI installed and authenticated, verify a
downloaded asset against this repository:

```text
gh attestation verify docexec-v1.0.2-windows-x86_64.zip --repo emmy470/docexec
```

The repository's `scripts/verify_release.py` performs the complete channel
check: GitHub Release assets, `SHA256SUMS`, `manifest.json`, embedded schema
files, GitHub attestations, PyPI metadata and PEP 740 provenance, a fresh
public-index install, and GHCR multi-architecture digests with provenance and
SBOM attestations. It requires network access and a GitHub token for the
attestation API:

```text
python scripts/verify_release.py --version 1.0.2
```

## Manifest

The combined `manifest.json` records the release version and source commit,
then lists each native target. Every platform entry includes:

- schema version, project version, and source commit;
- platform, architecture, Python version, and build time;
- archive filename, size, SHA256, executable name, and bundle root;
- the smoke tests completed on the native runner.

The same information for one target is uploaded by that target's build job as
`manifest-<platform>-<arch>.json` and merged only after all four targets
succeed. A missing or duplicate target blocks the release.

## Runtime requirements

The docexec process and its Markdown/RST parser need no external Python
installation. The commands inside checked documents still run in the target
system:

- `bash`, `sh`, `shell`, and `console` blocks need Bash;
- `powershell` and `pwsh` blocks need PowerShell;
- `cmd` and `bat` blocks need `cmd.exe`;
- `python` blocks need `python3` or `python` on `PATH`.

Shells and external Python interpreters are not bundled. A missing interpreter
is reported as a skip with a reason; it is not silently passed.

## Platform behavior

### Windows

Extract the `.zip` file and run `docexec.exe` from the extracted directory.
Keep `_internal/` next to the executable. SmartScreen may warn because the
artifact is unsigned.

### Linux

Extract the `.tar.gz` file and run the executable:

```text
tar -xzf docexec-v1.0.2-linux-x86_64.tar.gz
./docexec-v1.0.2-linux-x86_64/docexec --version
```

The executable bit is preserved by the tar archive.

### macOS

Extract the archive matching the machine architecture:

```text
tar -xzf docexec-v1.0.2-macos-arm64.tar.gz
./docexec-v1.0.2-macos-arm64/docexec --version
```

Use the `macos-x86_64` archive on Intel Macs. Gatekeeper may reject the
unsigned executable. The supported alternatives are installing the PyPI
package with `pipx`/`uv` or building from source; do not assume that macOS has
already trusted the binary.

## Native smoke checks

The build script refuses to package unless its host platform and architecture
match the requested target. Before writing the platform manifest, it verifies:

1. `docexec --version` and `docexec --help` work with an empty `PATH`, proving
   that the packaged runtime does not depend on an external Python executable.
2. A synthetic documented command executes and returns the expected output.
3. Source file and code line numbers survive extraction and reporting.
4. The Python-native example runs through an external Python interpreter.
5. The RST example parses and executes.
6. The completed archive extracts and its executable starts successfully.

The `standalone` GitHub Actions workflow runs those checks on all four native
runners. The release workflow repeats the builds and refuses to publish unless
the four manifests agree on version and commit.

## Build locally

Install the development dependencies and run the build script on the matching
operating system and architecture:

```text
python -m pip install -e ".[dev]"
python scripts/build_standalone.py --platform windows --arch x86_64
python scripts/build_standalone.py --platform linux --arch x86_64
python scripts/build_standalone.py --platform macos --arch arm64
python scripts/build_standalone.py --platform macos --arch x86_64
```

Only the command matching the current host can run. Archives and per-platform
manifests are written to `dist/standalone/`.

After all four platform manifests have been collected, merge and verify them:

```text
python scripts/merge_release_assets.py \
  --standalone-dir dist/standalone \
  --python-dist dist/python \
  --output-dir dist/release
```

## Distribution boundary

The standalone program is an alternate delivery format, not a security
sandbox. It runs documented commands with the current user's permissions and
retains the boundaries described in [Security](security.md). The PyPI package
remains the primary upgrade path; standalone archives are intended for
offline, controlled, or Python-free environments.
