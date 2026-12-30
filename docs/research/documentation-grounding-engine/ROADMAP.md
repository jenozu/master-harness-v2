# Roadmap and handoff
Status: research only. Recommended post-V2.0 sequence, not authorized implementation.
DG.00 owner review: choose advisory-only scope, allowed public dependencies, privacy terms, cost cap, retention and threat boundary. Reject mandatory network or Node. Confirm exact API contract and upstream version evidence using approved public queries.
DG.01 offline prototype in disposable branch: local fixture provider, immutable manifest, normalization, claim verdicts, replay and negative tests; no network, no production DB migration. Gate G1/G2/G3/G5/G8.
DG.02 optional REST broker: explicit opt-in, allowlisted public query templates, key isolation, quota, cancellation, no redirects, failure semantics; no agent credentials. Gate G2/G7 and API contract tests.
DG.03 advisory context/handoff integration: bounded context references and independent claim checks; no modifications to acceptance predicate. Compare disabled vs enabled. Gate G1/G5/G6/G8.
DG.04 benchmark: execute paired arms with approved budget, report raw sanitized evidence and uncertainty. Gate G3/G4/G6.
DG.05 independent audit: security, evidence integrity, Windows/Linux compatibility, incremental reuse and release noninterference. Owner decides whether to adopt, defer or reject. Any future mandatory documentation gate requires separate design and explicit approval.
Rollback: disable feature, retain existing task/verification behavior, remove optional broker credentials, quarantine snapshots per retention policy. Do not delete existing evidence or migrate core state during pilot.
Open questions: exact version metadata returned for each endpoint, coverage of old releases, source revision availability, upstream licenses, vendor retention and quota terms, practical isolation on Windows, benchmark budget and effect size. No live API/CLI/MCP execution or new harness tests performed. Source review is not a comprehensive independent security audit.
Publication: documentation only under docs/research/documentation-grounding-engine/ on research/documentation-grounding-engine; PR against build/v2, no merge. Do not begin DG.00 implementation without explicit owner approval.
