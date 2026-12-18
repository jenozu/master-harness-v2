# Concurrency and locking

Task claims are coordinated transactionally in SQLite. The partial unique index permits only one active claim per task. Each claim carries a generation/fencing token, lease, heartbeat, agent/session identity, repository, branch, worktree, and starting commit. Expiry moves work to `INTERRUPTED`; recovery must verify worker state before reassignment.

Independent implementation uses isolated Git worktrees. Shared files and resources must be serialized or assigned to explicit integration work. Scope checks are advisory and must account for generated files, renames, and dependency changes; they are not a substitute for OS isolation.
