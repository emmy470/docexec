# GitLab CI

The GitLab template runs the released OCI image and writes the Markdown report
as a CI artifact. It is intended for merge-request pipelines and the default
branch.

## Include the template

Pin the template and image to the same release:

```yaml
include:
  - remote: https://raw.githubusercontent.com/emmy470/docexec/v1.0.2/templates/gitlab/docexec.gitlab-ci.yml
```

If remote includes are disabled in your GitLab instance, copy the template
into the repository and use `include:local` instead. The image is public and
does not require GitLab registry credentials.

## Configure paths

Override the job variables in the project or pipeline:

```yaml
docexec:
  variables:
    DOEXEC_PATHS: "README.md docs examples"
    DOEXEC_CONFIG: "docexec.toml"
    DOEXEC_FAIL_ON: "fail"
```

| Variable | Default | Meaning |
| --- | --- | --- |
| `DOEXEC_PATHS` | `README.md docs` | Whitespace-separated files, directories, or glob patterns |
| `DOEXEC_CONFIG` | empty | Optional configuration path; the checked-out repository is the working directory |
| `DOEXEC_FAIL_ON` | `fail` | `fail` returns the check result; `never` always exits successfully |
| `DOEXEC_REPORT` | `docexec-report.md` | Markdown report artifact |
| `DOEXEC_ERROR_LOG` | `docexec-error.log` | Captured stderr with parse and execution diagnostics |

The job uses the default `test` stage. If the project replaces the default
stages, define a `test` stage or override `docexec.stage`.

## Report and exit behavior

The report and error log are uploaded even when the job fails. The job exits
with docexec's result: `0` for pass/baselined/skip, `1` for a failed block,
execution error, or stale baseline, and `2` for a configuration or parse
error. When `DOEXEC_FAIL_ON` is `never`, GitLab sees a successful job while
the report still shows failures.

The template requires a Docker executor or another runner that can pull an OCI
image. It waits for the command runner; it is not a security sandbox. See
[Security boundary](security.md).

## Verification status

This repository verifies the template with contract tests: YAML structure,
pinned image tag, rules, artifact declarations, and a local shell simulation
of the job script covering success, failure, `--config`, `--fail-on`, report
output, and error-log capture. The simulation also runs the real `docexec`
CLI against a synthetic document where a POSIX shell is available.

These checks are a local substitute for a hosted pipeline. A real GitLab
pipeline has not been executed by this repository's CI; run one
merge-request pipeline after including the template to confirm runner access,
image pull, and artifact upload in your GitLab instance.
