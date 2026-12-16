# JSON report

`docexec check --format json` emits one JSON object suitable for CI consumers.
The top-level schema is versioned:

```json
{
  "schema_version": 1,
  "summary": {
    "pass": 1,
    "fail": 0,
    "skip": 0,
    "error": 0,
    "duration_ms": 12
  },
  "blocks": [
    {
      "file": "README.md",
      "line": 4,
      "code_start_line": 5,
      "lang": "bash",
      "code": "mytool --help\n",
      "directives": [
        {
          "name": "assert-exit",
          "value": "0",
          "line": 5
        }
      ],
      "status": "pass",
      "exit_code": 0,
      "duration_ms": 12,
      "stdout": "Usage: mytool\n",
      "stderr": "",
      "failures": [],
      "message": ""
    }
  ]
}
```

## Stable fields

`schema_version` identifies the report contract. Version 1 keeps the following
fields available:

- `summary.pass`, `summary.fail`, `summary.skip`, `summary.error`, and
  `summary.duration_ms`
- `blocks[].file`, `line`, `code_start_line`, `lang`, and `code`
- `blocks[].directives[]` with `name`, `value`, and `line`
- `blocks[].status`, `exit_code`, `duration_ms`, `stdout`, `stderr`,
  `failures`, and `message`

`failures` is an array of human-readable assertion failures. `message` is used
for execution-level diagnostics such as a missing `cwd` or a timeout; it is not
an assertion replacement. A future schema may add fields, but version 1 will
not remove or rename these fields.

Diagnostics belong on stderr; stdout contains only the JSON document.
