# Project configuration

Project configuration is intended to be a portable JSON/TOML manifest containing project identity, repository roots, source documents, phases, task graph, command policy, agent capabilities, approval policy, budgets, and acceptance criteria. Repository discovery writes a capability inventory under `.harness/` for reuse.

Configuration is data, not authorization by itself. Commands and restricted operations require explicit policy approval.
