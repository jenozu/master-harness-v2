"""Deterministic impact planner. It only plans: it never edits workflows or skips required hosted checks.

Tiers: 1 changed components, 2 + dependents, 3 + their integration checks, 4 every mandatory check
(final acceptance, exact checkpoint).
"""
from . import gitops
from .executor import evidence_key
from .util import HarnessError, path_match

DOCS = ["**/*.md", "**/*.rst", "LICENSE"]  # deliberately narrow: docs/conf.py or a .txt fixture is not prose
BROAD = [  # anything here has effects a path map cannot bound
    ".github/**", "**/requirements*.txt", "**/pyproject.toml", "**/package.json", "**/package-lock.json",
    "**/pnpm-lock.yaml", "**/yarn.lock", "**/*.lock", "**/go.sum", "**/migrations/**", "**/*.sql",
    "**/Makefile", "**/Dockerfile", "**/*auth*", "**/*security*/**", "**/.env*", ".harness/**",
]


def _match(path, patterns):
    return any(path_match(path, p) for p in patterns)


def plan(project, store, base, head="HEAD", repo=None, tier=2, files=None, cwd=None, release=False):
    """Plan checks for base..head. With `release`, the caller's base is ignored: the diff is always taken from
    the integration baseline (merge-base with the configured baseline), and tier 4 applies, so a narrow
    last-commit plan can never certify a whole branch (COR-10)."""
    repo = repo or next(iter(project.repos))
    cwd = cwd or project.repo_path(repo)
    cfg = project.ci
    conservative = []
    head_sha = gitops.rev(cwd, head)
    requested_base = base
    if release:
        tier = 4
        baseline = gitops.rev(cwd, project.repos[repo]["baseline"])
        base = gitops.git(cwd, "merge-base", baseline, head_sha, check=False).stdout.strip() or baseline
        files = None
    if files is None:
        try:
            files = gitops.changed_files(cwd, gitops.rev(cwd, base), head_sha)
        except HarnessError as e:
            files, conservative = [], [f"no trustworthy diff: {e}"]
    components = {n: c for n, c in project.components.items() if c.get("repository", repo) == repo}
    docs = cfg.get("docs_paths", DOCS)
    broad = BROAD + cfg.get("broad_paths", [])
    classes, changed = {}, set()
    for f in files:
        owners = [n for n, c in components.items() if _match(f, c.get("paths", []))]
        changed.update(owners)
        if _match(f, broad):
            classes[f] = "broad"
            conservative.append(f"{f}: shared, build, dependency, workflow, migration or security file")
        elif owners:
            classes[f] = "component:" + ",".join(owners)
        elif _match(f, docs):
            classes[f] = "docs"
        else:
            classes[f] = "unmapped"
            conservative.append(f"{f}: no component covers it, so its impact is unknown")
    if not components:
        conservative.append("no components are configured")
    if not files and not conservative:
        conservative.append("empty diff")

    impacted = dict.fromkeys(sorted(changed), "changed")
    if tier >= 2:
        frontier = list(changed)
        while frontier:
            current = frontier.pop()
            for name, c in components.items():
                if current in c.get("depends_on", []) and name not in impacted:
                    impacted[name] = f"depends on {current}"
                    frontier.append(name)

    selected = {}

    def select(cid, reason):
        selected.setdefault(cid, reason)

    mandatory = [c for c, d in project.commands.items() if d["mandatory"]]
    docs_only = bool(files) and all(v == "docs" for v in classes.values())
    if tier >= 4:
        for c in mandatory:
            select(c, "final acceptance runs every mandatory check")
    elif docs_only:
        for c in cfg.get("docs_checks", []):
            select(c, "documentation-only change")
    elif conservative:
        for c in mandatory:
            select(c, "conservative fallback")
    else:
        for name, why in impacted.items():
            for c in components[name].get("checks", []):
                select(c, f"component {name} ({why})")
            if tier >= 3:
                for c in components[name].get("integration_checks", []):
                    select(c, f"integration check of {name}")
    for c in cfg.get("always_checks", []):
        select(c, "policy: always run")

    checks = []
    from .executor import Executor
    validator = Executor(project, store)
    for cid, reason in selected.items():
        key = evidence_key(project, cid, {repo: head_sha}, {repo: cwd}, exact=tier >= 4)
        # QA02-F5: only evidence that passes the same validation actual execution uses is called applicable.
        inputs_key = evidence_key(project, cid, {repo: head_sha}, {repo: cwd}, False) if tier >= 4 else key
        valid = validator.reusable(key, inputs_key)
        if valid:
            evidence = f"run-{valid['id']:06d} applies (validated: clean harness checkout, digest, logs)"
        else:
            raw = store.one("SELECT id FROM runs WHERE key=? AND status='PASSED' ORDER BY id DESC", key)
            evidence = (f"must run (run-{raw['id']:06d} has the same key but is an unvalidated candidate: "
                        "not from a clean checkout, dirty, superseded by a newer failure, or its digest/logs do not "
                        "verify)") if raw else "must run"
        checks.append({"command": cid, "reason": reason, "tier": tier, "evidence": evidence,
                       "evidence_validated": bool(valid)})
    hosted = cfg.get("required_hosted_checks", [])
    equivalent = cfg.get("local_equivalent", [])
    omitted = {}
    for cid in sorted(set(project.commands) - set(selected)):
        d = project.commands[cid]
        if not d["mandatory"]:
            omitted[cid] = "optional check, not selected by impact"
        elif docs_only:
            omitted[cid] = "documentation-only change; not in ci.docs_checks"
        else:
            owners = [n for n, c in components.items() if cid in c.get("checks", []) + c.get("integration_checks", [])]
            omitted[cid] = (f"belongs to unaffected component(s) {owners}" if owners else
                            "not attached to any impacted component")
    result = {
        "repository": repo, "base": base, "requested_base": requested_base, "release": release,
        "head_sha": head_sha, "tier": tier, "changed_files": classes, "omitted_reasons": omitted,
        "impacted_components": impacted, "conservative_reasons": conservative, "checks": checks,
        "deferred": sorted(set(project.commands) - set(selected)),
        "final_acceptance": mandatory,
        "hosted_required": [h for h in hosted if h not in equivalent],
        "hosted_replaceable_locally": [h for h in hosted if h in equivalent],
        "workflow_changed": any(_match(f, [".github/**"]) for f in files),
        "projected_checks_avoided": len(set(mandatory) - set(selected)),
        "note": "Projection only. No workflow is modified and required hosted checks still apply. A non-release "
                "plan is for development feedback; only a release plan (cumulative from the baseline, tier 4) "
                "plus the hosted release gate can certify a branch.",
        "certifies_release": release,
    }
    store.set_meta("last_ci_plan", result)
    return result
