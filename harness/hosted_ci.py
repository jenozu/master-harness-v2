"""Hosted CI release gate (remediation SEC-06, COR-10).

Local VERIFIED is not release. A task or checkpoint becomes RELEASE_ELIGIBLE only when every required
hosted check reports success for that exact commit. Missing, pending, skipped, cancelled, neutral or
failed checks, a check that ran on a different SHA, an unreadable source, or (when the policy asks for
it) unknown branch rules all fail closed.

Sources:
  github  read-only GitHub REST calls (check runs, commit statuses, branch rules). A token from
          GITHUB_TOKEN or GH_TOKEN is used when present; nothing is written, no workflow is triggered.
  file    a JSON snapshot (tests, offline review, or another CI system exported by the owner).
"""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .util import HarnessError, canonical, iso, read_json
from .util import sha as digest

ELIGIBLE, BLOCKED = "RELEASE_ELIGIBLE", "BLOCKED"
OK_CONCLUSIONS = {"success"}


class SourceError(HarnessError):
    pass


class FileSource:
    name = "file"

    def __init__(self, path):
        self.path = Path(path)

    def observe(self, sha, branch=None):
        data = read_json(self.path)
        snap = (data.get(sha) if isinstance(data, dict) else None) or {}  # keyed by the exact commit (D11)
        return {"check_runs": snap.get("check_runs", []), "statuses": snap.get("statuses", []),
                "required_by_rules": snap.get("required_by_rules")}


class GitHubSource:
    name = "github"

    def __init__(self, repository, api="https://api.github.com", token=None, timeout=20):
        if "/" not in str(repository):
            raise SourceError("ci.hosted_source.repository must be 'owner/name'")
        self.repo, self.api, self.timeout = repository, api.rstrip("/"), timeout
        self.token = token if token is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))

    def _get(self, path, allow=()):
        req = urllib.request.Request(f"{self.api}/repos/{self.repo}/{path}",
                                     headers={"Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28",
                                              "User-Agent": "master-harness-v2"})
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in allow:
                return None
            if e.code == 401 and self.token:  # an invalid token must not hide a public repository's checks
                self.token = None
                return self._get(path, allow)
            raise SourceError(f"GitHub API {path}: HTTP {e.code}")
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise SourceError(f"GitHub API {path}: {e}")

    def observe(self, sha, branch=None):
        runs, page = [], 1
        while True:
            data = self._get(f"commits/{sha}/check-runs?per_page=100&page={page}")
            runs += data.get("check_runs", [])
            if len(runs) >= data.get("total_count", 0) or not data.get("check_runs"):
                break
            page += 1
        status = self._get(f"commits/{sha}/status") or {}
        rules = None
        if branch:
            data = self._get(f"rules/branches/{branch}", allow=(403, 404))
            if data is not None:
                rules = []
                for rule in data:
                    if rule.get("type") == "required_status_checks":
                        rules += [c.get("context") for c in rule.get("parameters", {}).get(
                            "required_status_checks", [])]
            prot = self._get(f"branches/{branch}/protection/required_status_checks", allow=(403, 404))
            if prot is not None:
                rules = (rules or []) + list(prot.get("contexts", []))
        return {"check_runs": [{"name": r.get("name"), "status": r.get("status"),
                                "conclusion": r.get("conclusion"), "head_sha": r.get("head_sha"),
                                "id": r.get("id"), "url": r.get("html_url")} for r in runs],
                "statuses": [{"context": s.get("context"), "state": s.get("state"), "sha": sha}
                             for s in status.get("statuses", [])],
                "required_by_rules": rules}


def source_from(config, root):
    cfg = config or {}
    kind = cfg.get("type")
    if kind == "github":
        return GitHubSource(cfg.get("repository", ""), cfg.get("api", "https://api.github.com"))
    if kind == "file":
        path = Path(cfg.get("path", ""))
        return FileSource(path if path.is_absolute() else Path(root) / path)
    raise SourceError("no hosted CI source is configured (ci.hosted_source)")


def evaluate(sha, required, observed, require_rules=False):
    """Pure decision. Returns (verdict, reasons, effective_required)."""
    reasons = []
    rules = observed.get("required_by_rules")
    effective = list(dict.fromkeys(required))
    if rules is None:
        if require_rules:
            reasons.append("branch rules / protection could not be read (unknown ruleset)")
    else:
        effective += [r for r in rules if r and r not in effective]
    if not effective:
        reasons.append("no required hosted checks are configured")
    runs = observed.get("check_runs", [])
    statuses = observed.get("statuses", [])
    for name in effective:
        matching = [r for r in runs if r.get("name") == name]
        stat = [s for s in statuses if s.get("context") == name]
        if not matching and not stat:
            reasons.append(f"{name}: missing")
            continue
        wrong_sha = [r for r in matching if r.get("head_sha") != sha]
        if wrong_sha:
            reasons.append(f"{name}: reported for a different (or unrecorded) commit")
            continue
        bad_status = [s for s in stat if s.get("state") != "success"]
        if bad_status:
            reasons.append(f"{name}: commit status {bad_status[0].get('state')}")
            continue
        if matching:
            latest = max(matching, key=lambda r: r.get("id") or 0)
            if latest.get("status") != "completed":
                reasons.append(f"{name}: {latest.get('status') or 'pending'}")
            elif latest.get("conclusion") not in OK_CONCLUSIONS:
                reasons.append(f"{name}: {latest.get('conclusion') or 'no conclusion'}")
    return (ELIGIBLE if not reasons else BLOCKED), reasons, effective


def gate(h, sha, repository=None, task_id=None, force=False):
    """Read the configured source for `sha`, decide, and record the result immutably."""
    cfg = h.project.ci
    required = list(cfg.get("required_hosted_checks", []))
    hosted = cfg.get("hosted_source", {})
    repo = repository or next(iter(h.project.repos))
    poll = cfg.get("poll_seconds", 600)
    # D10: a cached answer is only reused for the identical question (checks, source, rules policy).
    fingerprint = f"{hosted.get('type', 'none')}:" + digest({"required": sorted(required), "source": hosted,
                                                         "rules": bool(cfg.get("require_branch_rules"))})[:16]
    if not force:
        prior = h.store.one("SELECT * FROM release_checks WHERE sha=? AND repository=? ORDER BY id DESC LIMIT 1",
                            sha, repo)
        if prior and prior["source"] != fingerprint:
            prior = None
        if prior:
            age = time.time() - _epoch(prior["created"])
            # QA01-02: every cached verdict, success included, is fresh for at most poll_seconds. A re-run
            # check, a revoked condition or a new branch rule can change eligibility at the same commit.
            if age < poll:
                return {"verdict": prior["verdict"], "reasons": json.loads(prior["reasons"]),
                        "record": prior["id"], "cached": True, "age_seconds": round(age, 1)}
    observed, source_name = {"check_runs": [], "statuses": [], "required_by_rules": None}, hosted.get("type", "none")
    try:
        source = source_from(hosted, h.project.root)
        source_name = source.name
        observed = source.observe(sha, hosted.get("branch"))
        verdict, reasons, effective = evaluate(sha, required, observed, bool(cfg.get("require_branch_rules")))
    except HarnessError as e:
        verdict, reasons, effective = BLOCKED, [f"hosted CI unavailable: {e}"], required
    if verdict == ELIGIBLE and not set(required) <= set(effective):
        verdict, reasons = BLOCKED, ["internal: required checks were not all evaluated"]
    with h.store.tx() as c:
        rid = c.execute("INSERT INTO release_checks(task_id,repository,sha,source,required,observed,verdict,reasons,"
                        "created) VALUES(?,?,?,?,?,?,?,?,?)",
                        (task_id, repo, sha, fingerprint, canonical(effective), canonical(observed), verdict,
                         canonical(reasons), iso())).lastrowid
        h.store.event("release_gate", task_id=task_id, sha=sha, verdict=verdict, reasons=reasons[:20], record=rid)
    return {"verdict": verdict, "reasons": reasons, "record": rid, "cached": False, "required": effective}


def _epoch(stamp):
    from datetime import datetime
    return datetime.fromisoformat(stamp).timestamp()


def needs_gate(h, spec):
    """Tasks that represent a release checkpoint must pass hosted CI before acceptance."""
    return bool(h.project.ci.get("required_hosted_checks")) and (spec["tier"] >= 4 or spec.get("release"))
