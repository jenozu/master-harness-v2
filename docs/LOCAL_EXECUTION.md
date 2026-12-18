# Local execution

Register a `CommandSpec` with an argument vector, working directory, timeout, expected exit codes, retry limit, network/credential flags, and an explicit approval. `LocalExecutor` refuses unapproved commands, uses `shell=False`, captures stdout/stderr in immutable run-specific files, records exit status and hashes in SQLite, and classifies application, infrastructure, and timeout outcomes.

A skipped, blocked, interrupted, or incomplete mandatory operation is not a passing aggregate. Evidence reuse must be tied to the exact relevant input fingerprint and command definition.
