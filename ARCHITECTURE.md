# Architecture

| Layer | Module |
|---|---|
| A Configuration | `config.py` (project, command manifest, plan) |
| B Planning | `discover.py` (inventory, checklist import, planning packet); the planning itself may be AI |
| C Orchestration | `core.py`, `state.py`, `graph.py`, `db.py`, `scheduler.py`, `verification.py` (exact-checkpoint records, evidence validation), `contracts.py` |
| Authorization | `authz.py` (owner signing key; signed trust and approvals) |
| D Execution | `executor.py`, `gitops.py`, `ci.py` (impact planner), `hosted_ci.py` (release gate) |
| E Agents | `adapters.py`, `context.py` |
| F Reporting and control | `cli.py`, `report.py`, `dashboard.py` |

```
plan + manifest --owner trust--> state.db
   scheduler: collect handoffs -> reconcile -> run SCRIPT tasks / verify -> accept -> dispatch agents
                                                     |                                   |
                                             runs/ (evidence)              worktree + packet per task
```

## Decisions and why

1. **SQLite with `BEGIN IMMEDIATE`** for claims. The reference used a JSON file with read-then-write, which
   cannot stop two workers taking one task. A partial unique index backs this up: one live claim per task.
2. **Trust by owner signature.** `project.json`, `commands.json` and `plan.json` authorise execution and
   acceptance. `harness trust` signs their hash together with every command definition, the executable each
   resolves to and the hash of each script it runs. Any edit, a different executable or a changed script stops
   the affected work until the owner signs again. Approvals are signed per exact checkpoint. The files are
   read only from the control checkout, so a worktree edit grants nothing.
3. **Git is the source of truth for what changed.** A handoff's file list must equal the diff; scope is checked
   against the diff, including both names of a rename.
4. **Stacked candidates, never auto-merge.** A dependent task's branch merges the verified candidates it
   needs. `main` is never written. Tasks sharing files are serialised the same way.
5. **Integration is a task.** A SCRIPT task depending on the others checks the combined tree at an exact
   commit, with no AI.
6. **Evidence is keyed by content**: command definition, commit (or, with a component map, declared inputs and dependencies), platform,
   Python version, passed-through variables. Tier 4 keys on the exact commit and runs every mandatory check.
7. **Uncertainty widens.** Unknown impact selects everything; a dead worker is only assumed dead with proof.
8. **JSON configuration, standard library only** — except `cryptography` for owner signing (owner decision D.01).
9. **One plain dashboard**, server-rendered and read-only. All control stays in the CLI.
10. **Verified means verified at one commit.** `verifications` rows bind head, all repository checkpoints, the
    trust hash, commands and run ids; acceptance revalidates them against live git and evidence.
11. **Local VERIFIED is not release.** Release checkpoints also need every required hosted check green for the
    exact SHA (`hosted_ci.py`), failing closed.
12. **Processes are identified by pid and start time**, so a reused pid never keeps a dead worker's claim.

State schema: `harness/db.py` (versioned migrations). Task states and permitted actors: `harness/state.py`.
