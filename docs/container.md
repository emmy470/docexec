# OCI image

The published image provides a reproducible Linux environment with Python,
Bash, and Git already installed. It is available for `linux/amd64` and
`linux/arm64` from GitHub Container Registry.

## Run

Mount the repository at `/work` so the image can read the documents and run
their relative commands:

```text
docker run --rm \
  -v "$PWD:/work" \
  -w /work \
  ghcr.io/emmy470/docexec:v1.0.0 \
  check README.md docs
```

On PowerShell, replace `"$PWD:/work"` with `"${PWD}:/work"`. The image's
entrypoint is `docexec`, so arguments after the image name are passed to it.
Inside a GitLab CI image job, override the entrypoint with an empty value so
the job shell can run.

The image runs as UID/GID `10001`. It can read a typical checkout but may not
be able to write into a bind mount owned by another user. If an example must
write into the repository, map the invoking user and provide a writable home:

```text
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  -v "$PWD:/work" \
  -w /work \
  ghcr.io/emmy470/docexec:v1.0.0 \
  check README.md docs
```

## Tags and platforms

- `v1.0.0` is the immutable release tag recommended for CI.
- `v1.0` follows patch releases in the 1.0 minor line.
- `latest` follows the newest release.
- `edge` follows the default branch and is not a release.

The release build publishes both `linux/amd64` and `linux/arm64`. Docker
selects the matching platform automatically; use `--platform` only when the
environment requires an explicit choice.

## Included tools and limits

The image contains Python 3.11, Bash, Git, and CA certificates. It does not
contain a project's dependencies, Node.js, PowerShell, `cmd.exe`, cluster
CLIs, or other commands that a document may require. Missing interpreters and
commands are reported rather than silently passed.

The image is a delivery and execution environment, not a hardened security
sandbox for untrusted documents. Documented commands run as the container user
with the container's network and filesystem access. Additional flags such as a
read-only root filesystem or a restricted network must be supplied by the
caller. The command runner boundary is described in
[Security boundary](security.md).
