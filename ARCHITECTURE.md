# Architecture

The harness is organized into configuration, planning, deterministic orchestration, local execution, provider adapters, and reporting/control layers. The first implementation keeps the deterministic core independent of all providers.

`harness.store.StateStore` owns transactional SQLite state, WAL mode, schema creation, event history, task dependencies, claims, lease generations, and recovery. `harness.executor` owns approved command definitions, bounded subprocess execution, logs, and evidence. `harness.scheduler` evaluates readiness. `harness.handoff` validates machine-readable agent results. `harness.adapters` defines the provider-independent contract and mock adapter. `harness.cli` exposes the local owner interface.

The command manifest is an authorization control, not an operating-system sandbox. Production, credential, destructive, external-publication, and protected-branch actions remain policy-gated.
