# Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every discovered block passed or was skipped |
| `1` | At least one block failed or had an execution error |
| `2` | Configuration, path, directive, or document parsing error |

`--fail-on never` changes only the final result for block failures; it does not
hide a configuration or parsing error. A skipped block is not a failure.

The JSON report is still emitted when the check result is `1`. It is not
emitted for a configuration or parsing error; the diagnostic goes to stderr.
