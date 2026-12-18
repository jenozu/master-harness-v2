# Reference audit

Source: https://github.com/jenozu/master-harness at `9d52e9cfe8e63e5de023cb5836416d11ef638414` (read-only clone).

## Read
README, task schema, the start of `tasks.py` and its function map, all of `run_checks.py` and `checks.json`,
`run-phase`, `phase-runner`, `verifier`, `builder-sonnet`, `deliver`, `plan-from-prd`, the `merge_gate.py`
header, the CI workflow, and the two `reference/trading-coordination` briefs named in the spec (the CI brief to
line 150; long lines truncated). Its tests were later run unchanged: 121 ran, 15 skipped, all passed.

**Not reviewed:** merge gate body, `check_harness.py`, `devserver.py`, `apply_template.py`, `context_check.py`,
VPS kit, rule library, `Implementation Brief.md`, the completion checklist.

## 1. Worth keeping
Stdlib only; commands as argument lists without a shell; no retry of genuine failures; script tasks cost no
model; human work tracked separately; merge rules read from the default branch so a work branch cannot loosen
them; keeping the lead's context small.

## 2. Limitations
- Task state is a JSON file (atomic replace, but no claim, lease or lock): parallel agents are not coordinated.
- One working tree; scope is an instruction to the builder, not a check.
- Check logs are overwritten per task and not tied to a commit; nothing can be reused safely.
- The allowlist is a prefix, so any script under `python` is allowed.
- A script run stops at the first failure; skipped dependants still exit 0.
- Progression needs a model session (lead and phase-runner); verification of app code needs a model.
- Single repository; single provider (Claude Code agents and skills).

## 3. Redesigned
State, claims, execution evidence, phase progression, verification, handoffs, provider interface.

## 4. Requirements retained
From the follow-up brief: fail-closed aggregate, per-attempt journal, interrupted is never pass, independent
work continues, portable handoff, Windows launchers. From the CI brief: the tiers, conservative fallback,
exact-commit acceptance, no silent removal of required checks.

## 5. Added
Transactional claims, leases, fencing, worktrees, scope enforcement, immutable evidence, reuse, impact plans,
cross-repository acceptance, provider-independent adapters, recovery, approval queue, dashboard.

## 6. Unverified assumptions
The briefs' statements about the trading repositories, and v2.2.1 behaviour beyond the files above.
