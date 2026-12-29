# Baseline benchmark report — measurements, not predictions

Pinned source ce4741de93964818259e74bcf9514fa051587041. All runs on disposable synthetic data, no production project, live agent, network workload, real owner key or release CI. Linux x86_64 kernel 6.18.64, glibc 2.41, Python 3.12.16, Git 2.56.1, cryptography 50.0.0. Shared execution environment, hardware/load not controlled, no separate RSS for children. Cargo not available on PATH; no Rust executable, PyO3, build, comparison, or measured Rust acceleration. No full suite. Three repetitions are exploratory, insufficient for distribution or stability claims. First launch attempt using /usr/bin/time failed because absent; no workload ran; subsequent Bash time measurements succeeded.

## 1. Existing end-to-end incremental benchmark (measured)

Actual benchmarks/incremental.py from pinned source creates six components and six tasks, one changed component per task, each check uses a 0.4s sleep. Each run created fresh temporary Git repos/worktrees and throwaway key. All tasks completed in all runs.

| Run | Selected | Executed | Reused | Verification seconds | Entire wall seconds | User / sys seconds |
|---|---:|---:|---:|---:|---:|---|
| 1 | 36 | 11 | 25 | 6.73 | 9.188 | 2.531 / 1.795 |
| 2 | 36 | 11 | 25 | 6.49 | 8.656 | 2.427 / 1.385 |
| 3 | 36 | 11 | 25 | 6.22 | 7.837 | 2.012 / 1.049 |
| Median | 36 | 11 | 25 | 6.49 | 8.656 | 2.427 / 1.385 |

69.44% execution avoidance is existing Python behavior. Eleven sequential simulated checks alone account for 4.4 seconds of artificial minimum wait across the benchmark. The counterfactual 36 executions is a count, not a measured all-check comparison in this study. No prediction that Rust removes those waits. Historical QA02 mapped/unmapped comparisons differ in environment and count; not pooled.

Reproduce from a clean checkout of pinned source in isolated scratch, existing dependencies installed, no real repository or credentials:
```bash
export TMPDIR="$(mktemp -d)"
export PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
for i in 1 2 3; do
  { time python benchmarks/incremental.py > "incremental-$i.json"; } 2> "incremental-$i.time"
done
python -m cProfile -o incremental.prof benchmarks/incremental.py > profile.json
python -c 'import pstats; pstats.Stats("incremental.prof").sort_stats("cumulative").print_stats(35)'
```
Use an isolated working directory for output, verify no mutation on actual project. Benchmark script itself cleans its temporary synthetic repo.

## 2. Profile (measured, separate instrumented run)

Wall 9.610s; verification 7.32s; 2,757,188 calls in 9.506s reported by profiler. Counts/cumulative seconds (nested and concurrent values not additive; cProfile overhead and thread accounting make these unsuitable as a precise wall breakdown):

| Function | Calls | Cumulative s |
|---|---:|---:|
| executor._spawn | 11 | 5.254 |
| gitops.git | 507 | 2.220 |
| executor.key_parts | 144 | 1.518 |
| executor.evidence_key | 103 | 1.061 |
| executor.relevant | 1167 | 0.737 |
| util.path_match | 66375 | 0.641 |
| executor._pump | 22/11 | 4.951 |

Ranking: subprocess wait is substantial; repeated Git invocations and key/path work are candidate overhead. Executor.run separately calculates evidence_key and key_parts; incremental and revalidation also call routines. Batch immutable snapshots per exact commit, precompute closures/maps, avoid duplicated calculations while checking mutable environment/tool/worktree conditions separately. Measure improved Python before deciding on Rust. Do not cache based only on branch name or stale working-tree state.

## 3. Pure computation scaling (measured, exploratory synthetic fixtures)

Direct calls to pinned Python graph.validate_graph, graph.unordered_overlaps, and executor.relevant, three timed iterations using perf_counter; independent same-repository tasks with distinct file scopes, single phase and no dependency edges; six mapped components/commands with scoped inputs and relevant path list. No disk traversal or Git invocation in these pure calls. Record all repeat timings in JSON.

| Tasks | Graph validation median s | Overlap detection median s | Overlap results |
|---:|---:|---:|---:|
| 100 | 0.000254 | 0.036238 | 0 |
| 500 | 0.000428 | 0.563152 | 0 |
| 1000 | 0.001039 | 2.233318 | 0 |

| Number of paths | Commands | Relevance median s | Relevant pairs |
|---:|---:|---:|---:|
| 100 | 6 | 0.084267 | 100 |
| 1000 | 6 | 0.894972 | 1000 |
| 10000 | 6 | 8.987363 | 10000 |

Peak RSS 16,916 KiB for the scaling Python process (cumulative high-water, not per-case or entire process tree). Graph validation fast in these empty-edge inputs; no proof for deep/dense DAGs. Pairwise overlap visits n(n-1)/2 candidate pairs, consistent with observed near-quadratic scaling at larger n. Relevance loops through commands and paths and repeatedly recomputes component ownership/dependency context. Improve algorithm first, including safe conservative glob indexes and iterative graph traversal. No claim that these sizes are typical user workloads.

Illustrative reconstruction (equivalent workload shape, not preserved exact fixture script): construct SimpleNamespace phases={"P":{"depends_on":[]}}, tasks keyed by T0..Tn with phase P, depends_on=[], repository="r", distinct literal file scopes; call graph.validate_graph and graph.unordered_overlaps. For relevance build six commands with per-component inputs, components with paths/checks, empty CI overrides; assign paths cyclically to six component prefixes. For each command and path call executor.relevant(project,cid,path,"r"), sum true results. Time each independently three times. The exact ad-hoc fixture script was not retained; raw outputs are retained, so these microbenchmarks should be regenerated with a checked-in, approved fixture before use as formal acceptance comparisons.

## 4. Future controlled measurements (proposed only)

Compare pinned Python, optimized Python and native candidate using identical fixture and process environment; no Rust result exists. Workloads: cold and warm 6/36 incremental, unmapped and incomplete map, env mutation/override, exact-tier acceptance; 100/1k/10k paths, 100/500/1k tasks with disjoint and overlapping scopes and deep/dense DAG; real Git object trees 1k/10k/100k files and mixed rename/delete/mode; 1/4/16 concurrent check workers; short no-op child, 0.4s sleep, high stdout/stderr volume, stalled child/descendant and timeout/cancel. Use 30+ paired timed reps after warmup, randomized order, repeat on Linux/Windows/macOS with documented machine/OS, compiler/lockfile, Git, Python, cache state. Track median/p95 wall, CPU, total process-tree peak RSS, IPC/startup, Git invocations, bytes, selected/executed/reused/invalidated, outcomes, false reuse/fail and cleanup. Report distributions/raw fixtures plus failures, no fabricated results or estimated savings presented as measured. Compare full workflow and microbench, not Rust vs Python isolated loops alone.
