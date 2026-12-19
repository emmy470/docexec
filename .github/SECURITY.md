# Security policy

## Supported versions

Security fixes are provided for the `1.x` release line. Use the latest release
from [GitHub Releases](https://github.com/emmy470/docexec/releases) or
[PyPI](https://pypi.org/project/docexec/) before reporting an issue.

## Reporting a vulnerability

Do not open a public issue for a security problem. Use GitHub's private
vulnerability reporting:

<https://github.com/emmy470/docexec/security/advisories/new>

If private reporting is unavailable, contact the maintainer through the
GitHub profile before disclosing details publicly. Include the affected
version, a minimal reproduction, and the expected impact. Do not include real
secrets, credentials, or private repository data in a report.

## Scope

`docexec` executes commands found in trusted documentation with the current
user's privileges. Executing a documented command is intentional behavior, not
a sandbox escape; see [Security boundary](../docs/security.md). Reports are
especially useful when they show a failure of an explicit boundary, such as:

- leaking `GITHUB_TOKEN`, `GITHUB_ENV`, `GITHUB_OUTPUT`, `GITHUB_PATH`, or
  `GITHUB_STEP_SUMMARY` into a command environment without an explicit
  `require-env` declaration;
- bypassing the link checker's URL credential rejection or private-network
  guard during online checks;
- escaping repository-root constraints for `cwd`, configuration, baseline, or
  report paths;
- exposing the GitHub Action comment token or workflow control files to the
  check subprocess;
- bypassing release asset, manifest, or attestation verification.
