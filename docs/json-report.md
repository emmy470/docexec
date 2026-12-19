# JSON report

`docexec check --format json` emits one JSON object suitable for CI consumers.
The top-level schema is versioned:

```json
{
  "schema_version": 2,
  "summary": {
    "pass": 1,
    "fail": 0,
    "skip": 0,
    "error": 0,
    "duration_ms": 12,
    "baselined": 0,
    "ignored_paths": 1,
    "stale_baseline": 0
  },
  "baseline": {
    "path": null,
    "loaded": false,
    "entries": 0,
    "matched": 0,
    "stale": []
  },
  "ignored_paths": [
    {
      "path": "docs/generated",
      "kind": "directory",
      "pattern": "docs/generated/**"
    }
  ],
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
      "message": "",
      "baseline": null
    }
  ]
}
```

## Stable fields in version 2

Version 2 preserves every version 1 field and appends baseline and ignore
visibility:

- `summary.pass`, `summary.fail`, `summary.skip`, `summary.error`, and
  `summary.duration_ms`;
- `summary.baselined`, `summary.ignored_paths`, and `summary.stale_baseline`;
- `baseline.path`, `loaded`, `entries`, `matched`, and `stale`;
- `ignored_paths[]` with `path`, `kind`, and `pattern`;
- `blocks[].file`, `line`, `code_start_line`, `lang`, and `code`;
- `blocks[].directives[]` with `name`, `value`, and `line`;
- `blocks[].status`, `exit_code`, `duration_ms`, `stdout`, `stderr`,
  `failures`, `message`, and `baseline`.

`status` is one of `pass`, `fail`, `skip`, `error`, or `baselined`.
`baselined` means a matching accepted assertion failure was suppressed by an
explicit baseline; the block's original `failures` and `exit_code` remain
available. Execution `error` results are never converted to `baselined`.

`baseline.stale` lists entries that no longer match a current failure. Stale
entries make the default `check` exit with code `1` and are counted by
`summary.stale_baseline`. `ignored_paths` makes configured ignore decisions
auditable instead of silently dropping documents.

`failures` is an array of human-readable assertion failures. `message` is used
for execution-level diagnostics such as a missing `cwd` or a timeout; it is not
an assertion replacement. Diagnostics belong on stderr; stdout contains only
the JSON document.

## Schema files

The packaged machine-readable schemas live inside the Python package:

- [`report-v2.schema.json`](../src/docexec/schemas/report-v2.schema.json)
- [`baseline-v1.schema.json`](../src/docexec/schemas/baseline-v1.schema.json)
- [`links-v1.schema.json`](../src/docexec/schemas/links-v1.schema.json)

## Compatibility policy

- A new `schema_version` is published when a field is removed or renamed, a
  required semantic changes, or a status/kind enum is extended.
- Additive fields within the same schema version are optional for consumers;
  consumers must ignore fields they do not recognize.
- Consumers must treat an unrecognized block status conservatively as
  non-passing rather than as success.
- Version 1 required fields remain present in version 2. Migration details are
  recorded in [Migration notes](migrations.md).

The packaged schemas do not set `additionalProperties: false`, so they enforce
required fields, types, patterns, and enums while accepting additive optional
fields. The baseline loader likewise ignores unknown optional keys. The full
1.x contract and deprecation window are described in
[Compatibility policy](compatibility.md).
