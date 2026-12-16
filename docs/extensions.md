# Extension boundaries

Version 0.5 does not include a dynamic plugin loader. Core parsing, execution,
assertions, exit codes, and report summaries remain owned by `docexec`.

## Stable extension seams

External tools and future integrations should build on these explicit
contracts:

- CLI commands and options, including the `check` exit codes;
- the versioned JSON report schema (`schema_version: 2`);
- the versioned baseline file (`version: 1`);
- the separate links command and its `schema_version: 1` JSON output;
- documented annotations and `docexec.toml` version 2 configuration.

Internal modules, private functions, and the CLI's Rich text layout are not
extension APIs. Integrations should consume the JSON contract rather than
scraping terminal output.

## Future plugin gate

Before a plugin runtime is added, a future release must define and test all of
the following:

1. Explicit opt-in. Loading a plugin must require a user-supplied CLI option or
   configuration entry; it must never happen automatically from checked
   documents.
2. No silent suppression. A plugin cannot turn a failure, error, or stale
   baseline into a pass or change the meaning of core summary counts.
3. Isolated failure. A broken plugin must produce a visible error and must not
   corrupt the core report or hide normal block results.
4. Stable data boundary. Plugin inputs and outputs must use versioned,
   validated data rather than importing arbitrary project code into the core
   process.
5. Security documentation and compatibility tests before any release claim.

Until those conditions are met, extensions should run as separate commands
around `docexec check` and consume its exit code and JSON report.
