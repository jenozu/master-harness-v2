# V2.0 release restrictions (owner decision D.02 / IM.07)

The owner has decided that **V2.0 is a restricted release** for trusted, cooperative agents on controlled,
low-risk projects. Hardened controller/worker isolation is a **mandatory V2.1 milestone**, and it must be
delivered before any unrestricted or unattended operation.

## Supported platforms (owner decision D.03)
V2.0 supports **Windows and Linux**, and both are mandatory in the hosted release gate: Linux with Python 3.10
and 3.12, Windows with Python 3.12. A failed, cancelled or missing mandatory job keeps `required` from passing.
**macOS is not supported or verified in V2.0.** Support and mandatory verification are deferred to V2.1. Code
that handles macOS stays in place but carries no compatibility claim.

## Permitted use (V2.0)
- Agents are trusted and cooperative: your own configured tools, not code or agents from unknown parties.
- Projects are low-risk: no production credentials, no deployment rights, no customer data. Any project
  repository can be restored from its remote.
- Operation is attended or periodically reviewed by the owner. Unattended runs are limited by the scheduler
  budgets (`--max-seconds`, livelock limit).

## Not permitted in V2.0
- Untrusted or third-party agents, or running untrusted code from agents.
- Treating the harness as a security boundary between agents and the owner's account.
- Unattended operation on projects that hold secrets, production access or irreversible operations.

## Safe deployment requirements
1. Keep the owner key file and passphrase outside every agent's reach. Unlock it only in your own terminal.
2. Server-side branch protection on every project remote. The harness never pushes or merges.
3. Don't put live secrets in the environment the harness passes to checks. Use `env_passthrough` sparingly.
4. Where it is available, set `security.network_isolation: "required"` (Linux namespaces). Elsewhere, network
   restrictions are only recorded.
5. Review `harness status` and the event log after unattended sessions. Investigate any `cancel_unconfirmed` or
   `scheduler_budget_reached` event.
6. Prefer a dedicated OS account or a VM/container for agents now, even though V2.0 doesn't require it.

## Outstanding security limitations
- Agents and their commands run as the owner's OS user. A hostile process with the same user can rewrite
  `state.db`, harness files or the bound public key. Signatures and the event chain make careless tampering
  detectable, not impossible.
- Git isolation on the agent side is cooperative.
- Network restriction is enforced only on Linux hosts that allow unprivileged namespaces.
- On Windows, grandchild processes of a check can outlive a crash.
- Approval `reason`, scope and restrictions are recorded but not enforced (see `APPROVAL_POLICY.md`).
- Redaction is based on patterns and values.

## V2.1 roadmap: hardened controller/worker isolation (mandatory)
| Step | Deliverable | Acceptance |
|---|---|---|
| V2.1-1 | Threat model and design review: controller account, worker account or container, shared-object boundary | Owner-approved design |
| V2.1-2 | Controller runs as a separate principal; `state.db`, harness code, key and trust records are not writable by workers | Adversarial test: a worker process can't modify state or the bound key |
| V2.1-3 | Workers run in a separate OS account or VM/container with only their worktree mounted read-write | Test: a worker can't read the owner key file or other worktrees |
| V2.1-4 | Network policy enforced on every supported platform, or the release is refused where it isn't | Platform matrix tests |
| V2.1-5 | Process-tree containment on Windows (job objects) | Test: no orphaned grandchildren after a crash |
| V2.1-6 | Independent security review of the isolation | Review with no unresolved HIGH findings |
| V2.1-7 | Release-gate switch: unattended or unrestricted mode is refused unless the isolation self-check passes | Test |

Until V2.1 is accepted, the restrictions in this file apply.

## V2.1 roadmap: macOS
Add macOS back to the hosted matrix as a mandatory job, pass the full suite on it at an exact SHA, and only
then claim support.
