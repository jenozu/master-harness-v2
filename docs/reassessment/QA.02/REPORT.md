# QA.02 — Incremental Verification & Efficiency

Date: 2026-12-29 (America/Toronto). Verdict: **REVISE**. Owner acceptance: **not granted**.

## 1. Scope and checkpoint

Read-only targeted reassessment of `jenozu/master-harness-v2`, PR #1, branch `build/v2`, at **f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc**. The freshly cloned remote-tracking branch matched this SHA; the checkout was detached at it. Original audited checkpoint: `dc43d5e3ab86180b0f76a286b488c582b448ff4d`. Original reference checkpoint remains `9d52e9cfe8e63e5de023cb5836416d11ef638414`; its unrelated code was not fetched or re-audited for this workstream.

No remote writes, commits, merges, settings changes, hosted CI triggers, paid APIs or real providers. Local tests used disposable repositories and throwaway test identities. Target checkout remained clean. Execution environment: Linux, Python 3.12.16. No local Windows/macOS or actual Node/TypeScript runtime tests were performed.

## 2. Evidence provenance and reuse

| Class | Evidence | Treatment |
|---|---|---|
| Independently inspected source | AGENTS.md, STATE, ROADMAP, authoritative specification §§18,20–23, remediation index/instructions/checklist/matrix/compliance/decision register, EVIDENCE_LEDGER, CI_OPTIMIZATION; incremental.py, ci.py, relevant executor/core/verification/config/context/gitops code; eight incremental regressions and benchmark | Used to trace the actual selection, key generation, reuse, verification and reporting paths |
| Verified existing evidence | GitHub run 52558490236 and its job results, retrieved through GitHub connector | Exact head SHA matches requested checkpoint. changes, Ubuntu 3.10/3.12, Windows 3.12, macOS 3.12 and required all completed successfully. Job steps show full unittest invocation succeeded. Existing hosted evidence reused; no new run triggered |
| Reused evidence | Original comparative audit at audit/independent-comparison; original finding matrix; independent verification round-1/round-2 summaries and implementer final-rerun inventory | Historical context only. Their independent status remains attributable to their original authors. Final reruns are explicitly implementer evidence, not this auditor's independent execution |
| Independently executed | Eight test_incremental tests; three Evidence tests and one ReleasePlan test; supplied benchmark; targeted dependency/configuration/environment/planner/release fixtures | Results below and reproduction appendix |
| Unverified claims | Broad mixed-language correctness, actual AI token/cost reduction, real-provider context savings, all historical adversarial outputs, non-root capability behavior | No acceptance inferred |
| Environmental limitation | Initial ordinary HTTPS clone hit local certificate-chain error; one clone used invocation-scoped TLS verification override | Source checkpoint also corroborated through GitHub connector. No persistent Git setting changed |

The requested `docs/remediation/benchmarks/incremental.py` does not exist at this checkpoint. The index's relative link is wrong; the actual executable is `benchmarks/incremental.py`. Recorded output is `docs/remediation/verification/benchmark-incremental.json`.

B-01: the ledger records one unidentified intermittent failure, followed by unsuccessful reproduction attempts. This is an unresolved traceability gap, not proof of a current reproducible blocker. I did not attempt to reproduce it or rerun full suites. Preserve verbose output on subsequent justified runs.

## 3. Original findings: current disposition within QA.02

| Original finding | Current targeted disposition |
|---|---|
| COR-07 evidence provenance / §22 input validity | Digest/log corruption checks work in the targeted regressions, but **partially resolved overall**: incomplete dependency/environment fingerprints allow stale passes |
| COR-10 under-classified CI plan | Direct/transitive dependent selection and cumulative release planning work. **Partially resolved overall**: conservative selection does not invalidate scoped cached results; release:true task semantics differ from tier 4 |
| COR-01 exact-checkpoint validity | Existing verification rows and post-check safeguards retained; source inspected and applicable evidence reused. Tier-4 exact-commit keys remain conservative. Scoped-key correctness is still insufficient; no broad closure granted |
| SEC-06 hosted gate | Existing exact-SHA hosted gate retained; source and successful hosted evidence reused. This audit did not retest every hostile GitHub response or inspect branch-protection settings |
| SEC-07 verification script integrity | Script pinning retained. No request to weaken it; dependency fixes must preserve it |
| MH2-R15 / R16 | R15 must reopen. R16's documented evidence inventory and bounded review policy are useful, but do not establish full correctness or measured AI savings |

## 4. Independently executed targeted verification

- `PYTHONPATH=tests python -m unittest test_incremental -v`: **8/8 pass**.
- `PYTHONPATH=tests python -m unittest test_adversarial_integrity.Evidence test_adversarial_integrity.ReleasePlan -v`: **4/4 pass**.
- Benchmark: **36 selected, 11 executed, 25 reused**, six tasks COMPLETED; verification-time sum **6.46 seconds** here versus recorded **5.33 seconds**. Counts reproduce; timing is machine-specific.
- Direct and transitive dependency fixture: planner selected shared → api → web. Reuse engine ran shared and reused api/web. Explicit non-reuse execution of api/web **failed**.
- Task-verification variant: shared's existence check legitimately passes while consumers reject the changed content. `Harness.verify(CHANGE)` returned **PASSED**, selecting 3, executing 1 and reusing 2 stale consumer passes.
- Unmapped tsconfig.json change: planner selected all three checks; reuse engine nevertheless proposed reusing all three. This test establishes ignored configuration invalidation, not an actual TypeScript compilation failure.
- Inherited LANG change: reuse returned **PASSED**; same check with reuse disabled **FAILED**.
- Corrupted saved stdout: actual incremental decision correctly became run, but ci.plan still described that evidence as applicable.
- `release:true` with default tier 1: required_checks returned only api, omitted mandatory web, and verify returned **PASSED** despite web's deliberately failing input. No hosted gate was bypassed or disabled; none was configured in this fixture.

## 5. Findings and targeted correction instructions

### QA02-F1 — HIGH / release-blocking: dependency selection does not invalidate dependent evidence

Source: `harness/ci.py` dependent traversal; `harness/executor.py:339–358`; `harness/core.py:702–757`.

The planner traverses configured component dependencies, but key_parts only fingerprints each command's explicit inputs plus a fixed lockfile list. It does not include the component dependency closure. A configured dependency chain therefore selects consumers but can reuse their stale passes. The task-level reproduction passed with two stale checks; fresh consumer execution failed.

Manual inputs can include the entire transitive dependency closure and avoid this fixture. However, the harness neither derives that closure nor validates its completeness, and the trusted component graph already states the missing dependencies. This is a correctness defect in the claimed dependency-aware verification, not evidence that component selection is absent.

Correction: bind cache validity to a sound dependency closure, or conservatively rerun consumers when that closure is incomplete. Version/invalidate prior keys after changing this policy. Add direct/transitive tests comparing reuse-enabled and forced execution outcomes, including a passing producer check with failing consumer checks. Do not weaken script pinning.

### QA02-F2 — HIGH / release-blocking: conservative escalation can collapse back into reuse

Source: `harness/ci.py` conservative fallback and `harness/core.py` required_checks/verify; executor.key_parts.

Unmapped/shared configuration changes select every mandatory check, but the selection reason is not passed to the reuse policy. A change to tsconfig.json outside scoped inputs leaves every key unchanged. Thus “everything selected” does not establish “everything invalidated or executed.” Unknown impact cannot justify declaring all earlier evidence unaffected.

Correction: propagate conservative invalidation into execution, use a whole-tree/global configuration epoch, or conservatively include uncertain inputs. Cover unmapped paths, relevant compiler/test configs, workflow/security/build changes, missing component maps and changed dependency declarations. Explain selection and reuse separately. A force-run policy is acceptable where precise dependency analysis is unavailable.

### QA02-F3 — HIGH / release-blocking: actual environment is wider than the fingerprint

Source: `harness/executor.py:33–38,107–128,339–358`.

Execution inherits BASE_ENV, including LANG and LC_ALL, but evidence hashes only explicitly declared env_passthrough values plus manifest definition. A locale-sensitive check reused its old pass after LANG changed; forced execution failed.

Source inspection also shows only host Python version and OS/machine in key_parts. Node/TypeScript/compiler/runtime versions are not automatically fingerprinted; executable trust checks compare resolved paths, which does not establish an unchanged binary/version at the same path. That runtime-upgrade case was not independently executed.

Correction: fingerprint effective execution environment and relevant toolchain identities, or constrain execution to an explicitly modeled stable environment. Include compatible cache versioning and tests for inherited locale, declared passthrough, runtime/tool upgrades and package/compiler configuration. Preserve redaction and credential boundaries.

### QA02-F4 — HIGH / release-blocking: release:true does not imply mandatory local escalation

Source: `harness/config.py` task normalization; `core.py:702–708,756–757`; `hosted_ci.required`.

release:true triggers hosted gating when configured, but local selection and exact-key scope test only tier>=4. A release:true task defaults to tier 1, can omit another mandatory local check, and passes its limited verification. CLI ci.plan --release is a separate correct path and does not fix task verification semantics.

Correction: normalize release tasks to tier 4, apply release semantics consistently to selection/key scope/acceptance, or reject release:true with an incompatible tier. Regression: omitted mandatory failing check prevents a release:true checkpoint from passing. Continue requiring configured hosted results at the exact SHA.

### QA02-F5 — MEDIUM / mandatory specification deficiency: planner overstates evidence applicability

Source: `harness/ci.py:100–105`, `incremental.reassessment`.

ci.plan queries PASSED and dirty=0 directly and emits “still applies”; it does not verify checkout provenance, row/event integrity or logs. After tampering with stdout, actual incremental.decide correctly requested run while ci.plan still labeled the old run applicable. The reassessment packet incorporates this impact output, so reviewers can receive a misleading reuse claim.

Correction: share the validated eligibility routine or label these entries unvalidated candidates. Keep actual execution's existing fail-closed behavior. Test corrupt logs, rewritten rows and non-verification checkouts in both planner and packet output.

### QA02-N1 — non-blocking improvement: documentation and measurement precision

Fix the broken benchmark link. Explain that benchmark verification seconds exclude pre-verification checkout creation and broader orchestration. Metrics emitted only after run_checks returns omit unfinished verification attempts; retry attempts may also be narrower than returned-result counts. Do not label these totals complete end-to-end resource consumption. B-03's mode/type omission is source-confirmed in tracked(): blob IDs omit mode/type in scoped keys; it merits mandatory key-hardening review rather than assuming it can never affect correctness. No mode/type failure reproduction was run here.

## 6. Coverage of all twelve requested capabilities

| Capability | Assessment |
|---|---|
| Persistent verification evidence | Present; DB records, timestamps, logs, digests and persisted reuse validated by source and targeted integrity tests |
| Dependency-aware selection | Direct/transitive traversal works for manually configured graph |
| Direct/transitive dependency tracking | Manual component declarations; not import/dependency inference; cache closure missing (F1) |
| Selective invalidation | Works for declared inputs and listed lockfiles; unsafe for unmodeled dependencies/config/environment |
| Safe cross-commit reuse | Demonstrated only when complete relevant inputs remain stable; not generally safe yet |
| Config/environment invalidation | Command-definition and host-Python tests pass; inherited environment and unknown config fail (F2/F3) |
| Interrupted recovery | Existing targeted recovery test passes: 3 selected, 2 reused, 1 executed after restart; no full crash matrix rerun |
| Targeted reassessment packets | Implemented and affected-task regression passes; inherited planner applicability claim is unreliable (F5) |
| Mandatory escalation | Tier 4 and cumulative release plan retain coverage; uncertain-change invalidation and release:true fail (F2/F4) |
| Bounded independent reviews | Persisted attempts/max_attempts and global assignment limits exist; ledger stopped after two review rounds. No distinct evidence-based review-round cache or automatic minimal re-review engine demonstrated |
| Unsafe reuse prevention | Corrupt logs/rows and other-checkout evidence rejected in executed regressions; incomplete inputs remain unsafe |
| Accurate efficiency measurement | Benchmark counts reproduce; wall-time scope and incomplete-attempt limitations prevent treating metrics as total resource savings |

## 7. Benchmark validity, languages and AI efficiency

The count arithmetic is genuine: six initial executions plus five subsequent single-component executions = 11; five reuses in each later verification = 25. This proves persistent reuse works in the intentionally isolated fixture. It is **not** a representative dependency correctness benchmark: six independent directories, manually declared inputs, one sleep/print script, no consumer imports, compiler configuration, runtime transitions or real test semantics. The declared check inputs even exclude the shared check script; script pinning provides a separate protection.

The 14.4 seconds comparison is 36 × 0.4 seconds of synthetic sleep, not an independently measured identical no-cache end-to-end control. Do not publish a general speedup ratio from comparing that number with partial verification wall time. Counts are valid within their stated scope; broad efficiency benefits remain conditional on sound invalidation.

Python, JavaScript and TypeScript file extensions have no special dependency interpretation in this keying logic. The generic command runner and manual path maps can support any of them, but no parser or compiler graph automatically establishes imports, project references, dynamic dependencies or generated fixtures. Whole-tree hashing is a safer conservative fallback with less reuse. Mixed-language generalization requires manually complete declarations today, and relevant non-Python runtime identities remain unmodeled.

AI context: focused packets, dependency handoff summaries, persisted continuation and configurable context budgets reduce opportunities for repeated loading. The reassessment command provides a useful manual review packet. It is not automatically a cache of semantic reviews, and no measured token/context-read/provider-call reduction is supplied. The demonstrated savings primarily concern deterministic check execution. Repeated mandatory project instructions can still be included in newly built packets. Source review and ledger policy support bounded work, not a measured AI savings claim.

## 8. Applicable original weighted rubric

Original rubric uses raw 0–10 multiplied by category weight. A targeted audit cannot responsibly replace whole-category scores covering unrelated security, recovery and orchestration behavior.

| Applicable category | Weight | Original A raw | Original weighted | QA.02 disposition |
|---|---:|---:|---:|---|
| Verification & test quality | 10 | 6.5 | 6.50 | Retain historical score only; current safety deficiencies prevent release closure |
| Specification compliance | 10 | 7.0 | 7.00 | Retain historical score only; §§21–23 and MH2-R15 remain partial |
| Architecture & maintainability | 15 | 8.0 | 12.00 | Retain historical score only; duplicated applicability logic contributes to F5 |

No new overall score assigned. The historical 69.75/100 is not a score for this checkpoint. Critical findings override numerical scoring. Other rubric categories are outside this workstream.

## 9. Release blockers, owner decisions and next reassessment

Within QA.02, F1–F4 block release of the claimed core efficiency requirement; F5 requires correction before declaring the specification fulfilled. Do not close MH2-R15 or assert all in-scope blockers are resolved. Tier-4 exact-commit verification and hosted gates provide valuable additional containment, but do not fulfill the required correctness of incremental verification itself.

Owner decisions: confirm that release:true must entail tier-4 semantics or choose explicit rejection of inconsistent configuration; choose automatic dependency closure versus validated manual declarations with conservative fallback; define the supported environment/toolchain fingerprint policy. These choices cannot waive stale-pass correctness while claiming the full requirement. Existing O-01 through O-05 remain separate owner gates; this audit did not decide them.

Correction work should be limited to F1–F5 plus honest documentation. Reassess with the supplied fixtures, narrow regressions for changed keying/selection paths, and relevant preserved security/release checks. No broad new audit or repeated B-01 reproduction is warranted. Invalidate affected historical cache keys when correctness policy changes. Hosted CI/full suites need separate authorization under this assignment.

## 10. Structured coordinator handoff

```json
{
  "workstream": "QA.02",
  "checkpoint": "f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc",
  "verdict": "REVISE",
  "status": "targeted_reassessment_complete",
  "release_blockers": ["QA02-F1", "QA02-F2", "QA02-F3", "QA02-F4"],
  "mandatory_specification_deficiencies": ["QA02-F5"],
  "targeted_regressions": {"executed": 12, "passed": 12},
  "benchmark": {"selected": 36, "executed": 11, "reused": 25, "verification_seconds": 6.46},
  "hosted_evidence": {"run": 52558490236, "exact_head_sha": true, "all_six_jobs_success": true, "reused": true},
  "full_suite_executed": false,
  "ci_triggered": false,
  "remote_modified": false,
  "owner_acceptance": false,
  "B01_reproduction_attempted": false,
  "next_action": "Reopen MH2-R15; correct dependency/config/environment cache validity, release task escalation and planner eligibility; perform one targeted independent reassessment of those changes."
}
```

## 11. Source links

- [Pinned source](https://github.com/jenozu/master-harness-v2/tree/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc)
- [Evidence key implementation](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/executor.py#L339-L358)
- [Task check selection](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/core.py#L702-L717)
- [CI planner](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/ci.py)
- [Hosted CI reused](https://github.com/jenozu/master-harness-v2/actions/runs/52558490236)
- [Original comparative audit](https://github.com/jenozu/master-harness-v2/blob/audit/independent-comparison/docs/audits/INDEPENDENT_COMPARATIVE_AUDIT.md)

## 12. Executable reproduction appendix

Run the following scripts from the root of a disposable checkout at the pinned SHA with Python 3.12. They create temporary local repositories and do not access providers, networks or remote repositories. The scripts use the repository's test support solely for fixture setup. The first fixture directly compares cached and forced execution; the second exercises the actual task verification path and release:true semantics; the third checks inherited environment invalidation.

### qa02_adversarial.py

```python
import sys,json,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command,agent,gitops
from test_incremental import commit
from harness import incremental,ci
c=Case();c.setUp()
try:
 cfg={'components':{'shared':{'paths':['shared/**'],'checks':['shared']},'api':{'paths':['api/**'],'checks':['api'],'depends_on':['shared']},'web':{'paths':['web/**'],'checks':['web'],'depends_on':['api']}}}
 cmds={'shared':command('shared/x.py',inputs=['shared/**']),'api':command('shared/x.py','api/x.py',inputs=['api/**']),'web':command('shared/x.py','web/x.ts',inputs=['web/**'])}
 h=c.project([],cmds,config=cfg,files={'shared/x.py':'ok','api/x.py':'ok','web/x.ts':'ok','tsconfig.json':'{}'})
 trees={'main':c.root}
 h.run_checks(list(cmds),trees,checkout='verification')
 base=gitops.rev(c.root)
 commit(c.root,{'shared/x.py':'BUG'})
 p=ci.plan(h.project,h.store,base)
 print('dependency_plan',[(x['command'],x['reason']) for x in p['checks']])
 print('dependency_reuse',[(d['command'],d['decision']) for d in incremental.plan(h,list(cmds),trees)['decisions']])
 print('cached',[(r['command_id'],r['status'],r.get('reused',False)) for r in h.run_checks(['api','web'],trees,checkout='verification')])
 print('forced',[(r['command_id'],r['status']) for r in h.run_checks(['api','web'],trees,checkout='verification',reuse=False)])
 commit(c.root,{'shared/x.py':'ok'})
 h.run_checks(list(cmds),trees,checkout='verification')
 base=gitops.rev(c.root);commit(c.root,{'tsconfig.json':'{"strict":true}'})
 print('unmapped_plan',[x['command'] for x in ci.plan(h.project,h.store,base)['checks']])
 print('unmapped_reuse',[(d['command'],d['decision']) for d in incremental.plan(h,list(cmds),trees)['decisions']])
 good=h.run_checks(['api'],trees,checkout='verification')[0]
 (h.project.dir/good['record']['stdout']['path']).write_text('tampered')
 print('tampered_actual',incremental.decide(h,'api',trees)['decision'])
 print('tampered_ci_plan',[(x['command'],x['evidence']) for x in ci.plan(h.project,h.store,base)['checks']])
finally:c.tearDown();c.doCleanups()
```

Observed output:

```text
dependency_plan [('shared', 'component shared (changed)'), ('api', 'component api (depends on shared)'), ('web', 'component web (depends on api)')]
dependency_reuse [('shared', 'run'), ('api', 'reuse'), ('web', 'reuse')]
cached [('api', 'PASSED', True), ('web', 'PASSED', True)]
forced [('api', 'FAILED'), ('web', 'FAILED')]
unmapped_plan ['shared', 'api', 'web']
unmapped_reuse [('shared', 'reuse'), ('api', 'reuse'), ('web', 'reuse')]
tampered_actual run
tampered_ci_plan [('shared', 'run-000001 still applies'), ('api', 'run-000002 still applies'), ('web', 'run-000003 still applies')]
```

### qa02_task_false_pass.py

```python
import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command,agent,gitops
c=Case();c.setUp()
try:
 cfg={'components':{'shared':{'paths':['shared/**'],'checks':['shared']},'api':{'paths':['api/**'],'checks':['api'],'depends_on':['shared']},'web':{'paths':['web/**'],'checks':['web'],'depends_on':['api']}}}
 cmds={'shared':{'argv':['{python}','shared_check.py'],'inputs':['shared/**']},'api':command('shared/x.py','api/x.py',inputs=['api/**']),'web':command('shared/x.py','web/x.ts',inputs=['web/**'])}
 tasks=[agent('SEED',['api/**'],['shared','api','web']),agent('CHANGE',['shared/**'],['shared'],depends_on=['SEED'])]
 h=c.project(tasks,cmds,config=cfg,files={'shared/x.py':'ok','api/x.py':'ok','web/x.ts':'ok','shared_check.py':'from pathlib import Path\nassert Path("shared/x.py").is_file()\n'})
 c.implement(h,'SEED','a',{'api/x.py':'ok2'}); print('seed',h.verify('SEED'));h.accept('SEED')
 c.implement(h,'CHANGE','b',{'shared/x.py':'BUG'});print('change',h.verify('CHANGE'))
 print('metrics',h.last_metrics)
finally:c.tearDown();c.doCleanups()
c=Case();c.setUp()
try:
 h=c.project([agent('REL',['api/**'],['api'],release=True)],{'api':command('api/x.py'),'web':command('web/x.js')},files={'api/x.py':'ok','web/x.js':'BUG'})
 c.implement(h,'REL','a',{'api/x.py':'ok2'})
 print('release_true_tier',h.task('REL')['spec']['tier'])
 print('release_true_checks',h.required_checks('REL',h.task('REL')['spec'],h.checkpoints_for('REL')))
 print('release_true_verdict',h.verify('REL'))
finally:c.tearDown();c.doCleanups()
```

Observed output:

```text
seed PASSED
change PASSED
metrics {'task_id': 'CHANGE', 'checks_available': 3, 'checks_selected': 3, 'checks_executed': 1, 'checks_reused': 2, 'checks_skipped_or_refused': 0, 'evidence_invalidated': [{'command': 'shared', 'prior_run': 1, 'reasons': ['relevant content changed: shared/x.py']}], 'seconds': 0.197, 'executed_seconds': 0.118}
release_true_tier 1
release_true_checks ['api']
release_true_verdict PASSED
```

### qa02_env.py

```python
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tests'))
from support import Case,command
from harness import incremental
c=Case();c.setUp();old=os.environ.get('LANG')
try:
 os.environ['LANG']='C'
 h=c.project([],{'locale':command(inputs=['src/**'])},files={'src/x.py':'ok','check.py':'import os\nassert os.environ.get("LANG") == "C"\n'})
 trees={'main':c.root}; h.run_checks(['locale'],trees,checkout='verification')
 os.environ['LANG']='qa02_changed'
 print('inherited_LANG_decision',incremental.decide(h,'locale',trees)['decision'])
 print('cached',h.run_checks(['locale'],trees,checkout='verification')[0]['status'])
 print('forced',h.run_checks(['locale'],trees,checkout='verification',reuse=False)[0]['status'])
finally:
 if old is None:os.environ.pop('LANG',None)
 else:os.environ['LANG']=old
 c.tearDown();c.doCleanups()
```

Observed output:

```text
inherited_LANG_decision reuse
cached PASSED
forced FAILED
```
