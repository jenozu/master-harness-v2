# ROUND-03 findings


| Finding | Status | Independent evidence |
|---|---|---|
| QA02-F2 | VERIFIED_RESOLVED | Original no-map stale-consumer reproduction now requires fresh execution and produces FAILED, agreeing with forced execution. Missing command membership, missing closure paths and ambiguous repository maps conservatively invalidate. Known unaffected mapped components retain reuse. |
| QA02-F3 | VERIFIED_RESOLVED | Original TMPDIR reproduction now invalidates and executes FAILED. Regression subcases cover TEMP, TMP and TMPDIR, including restored identical environments reusing evidence. Additional child-process assertions establish all three command overrides are actually received and remain reusable despite irrelevant inherited changes. Actual stored policy-v2 evidence is rejected under v3. |
| QA02-N1 | Non-blocking backlog, unchanged scope | Interrupted/retried-attempt accounting caveat remains open. No N1 research or new metrics feature requested. |

F1/F4/F5 remain previously resolved evidence from ROUND-02; they were not reassessed here.


## Declared-map limitation


Inspected the pinned executor.py/incremental.py diff, benchmark, directly relevant fixture changes and CI_OPTIMIZATION documentation, and retrieved final-corrections/HANDOFF.json and correction-register IM.02-R2 rows. Version 3 keys incorporate whole-tree content when the map cannot bound a command: no repository map, no component lists the command, or a closure component lacks paths. Multi-repository maps require explicit repository ownership where otherwise ambiguous. Relevant paths and explanatory reasons now use repository-specific classification.

TEMP/TMP/TMPDIR are no longer removed from inherited fingerprinting. Explicit command settings replace those inherited values in execution and prevent irrelevant inherited values from altering the fingerprint. Command environment remains part of the key. Versioning separates prior policy keys.

Documentation explicitly states that an omitted depends_on edge in an otherwise structurally complete map cannot be detected. This matches source behavior: dependency_closure traverses declared edges, not language imports. Therefore VERIFIED_RESOLVED covers missing/detectably incomplete maps and correctly declared independent components, **not automatic discovery of undeclared dependencies**. Owners must maintain complete declarations, or choose conservative whole-tree verification rather than claiming narrow reuse is proven. This limitation is recorded, not suppressed or tested as an unrelated enhancement.

