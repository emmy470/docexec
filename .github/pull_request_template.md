## Summary

Describe the behavior change and the linked issue.

## Validation

- [ ] `pytest` passes.
- [ ] `ruff check .` and `ruff format --check .` pass.
- [ ] `mypy src` passes.
- [ ] The relevant `docexec check` command or platform smoke passed.
- [ ] `CHANGELOG.md` is updated for user-visible changes.

## Compatibility and drift

- [ ] Annotation, config, report, and exit-code compatibility is stated.
- [ ] README/FAQ/roadmap/security wording matches the implementation.
- [ ] A regression test or synthetic fixture covers a bug fix.
- [ ] No secrets, internal hosts, customer data, or real credentials are included.

## Platform and safety

- [ ] Affected operating systems and interpreters are listed.
- [ ] The change does not imply a sandbox, network isolation, or credential
      isolation that is not implemented.
- [ ] Any destructive/install/deploy example has a skip reason or an explicit
      disposable-runner requirement.
