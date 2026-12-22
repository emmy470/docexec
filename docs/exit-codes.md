# Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every discovered block passed, matched an explicit baseline, or was skipped |
| `1` | At least one block failed, had an execution error, or had a stale baseline entry |
| `2` | Configuration, path, directive, or document parsing error |

`--fail-on never` changes only the final result for block failures and stale
baseline entries; it does not hide a configuration or parsing error. A skipped
block is not a failure. A baseline suppresses only matching assertion `fail`
results; execution errors remain errors and stale baseline entries remain
visible and failing by default.

A path argument or configured `paths` entry that is a glob matching no files is
a path error and exits with code `2`; it is not reported as an empty passing
check.

The JSON report is still emitted when the check result is `1`. It is not
emitted for a configuration or parsing error; the diagnostic goes to stderr.
