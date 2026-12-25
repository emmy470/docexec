# Contributing

Thanks for taking the time to improve `docexec`.

## Development setup

Use Python 3.11 or newer. CI covers Python 3.11–3.14 on Linux, Windows, and
macOS.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Run the same checks as CI:

```powershell
ruff check .
ruff format --check .
mypy src
pytest -q
```

## Pull requests

- Keep changes focused and include tests for behavior changes.
- Update `CHANGELOG.md` for user-visible changes.
- Preserve source line numbers and existing annotation syntax unless the change is explicitly breaking.
- Add synthetic fixtures instead of using private logs, credentials, customer data, or internal table names.
- Security-sensitive changes should explain how environment isolation and command execution are affected.

## Adding examples

Examples live under `examples/`. Each project should be self-contained and use
only synthetic data. Verify the intended outcome before opening a PR:

```powershell
docexec check examples\cli-tool\README.md examples\python-lib\README.md
docexec check examples\ops-docs\README.md
```

The first command exits `0`; the second intentionally exits `1`.

## Reporting bugs

Include the docexec version, operating system, minimal Markdown snippet, and
the actual report. Redact tokens, internal hosts, and customer data. Use the
repository Issue Forms for bugs, feature proposals, or documentation drift;
see [Issue triage](docs/issue-triage.md) for required evidence and severity.

For security vulnerabilities, use GitHub's private security advisory instead
of a public issue. See [Security boundary](docs/security.md).

## 作者与致谢

- **作者**：GitHub：https://github.com/emmy470 ｜ Gitee：https://gitee.com/KingSleyF
