"""Shared-contract compatibility for multi-repository integration (remediation COR-09, spec section 26).

project.json:
  "contracts": {
    "orders-api": {
      "provider": {"repository": "backend", "file": "contracts/orders.json"},
      "consumers": {"frontend": "contracts/orders-version.txt"},
      "match": "exact"            # or "major"
    }
  }
A version file is either JSON with a "version" field or plain text. Two repositories that each pass their
own checks never become an accepted integration checkpoint while a declared contract disagrees.
"""
import json

from .util import inside


def _version(root, rel):
    path = inside(root, rel)
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict) and "version" in data:
            return str(data["version"]).strip()
    except ValueError:
        pass
    return text.splitlines()[0].strip() if text else None


def _compatible(provided, expected, match):
    if provided is None or expected is None:
        return False
    if match == "major":
        return provided.split(".")[0].lstrip("v") == expected.split(".")[0].lstrip("v")
    return provided == expected


def validate_config(project):
    problems = []
    for name, c in project.contracts.items():
        prov = c.get("provider", {})
        if prov.get("repository") not in project.repos or not prov.get("file"):
            problems.append(f"contract {name}: provider needs a known repository and a file")
        for repo in c.get("consumers", {}):
            if repo not in project.repos:
                problems.append(f"contract {name}: unknown consumer repository '{repo}'")
        if c.get("match", "exact") not in ("exact", "major"):
            problems.append(f"contract {name}: match must be 'exact' or 'major'")
    return problems


def check(project, trees):
    """Problems for every contract the checked-out repositories take part in."""
    problems, snapshot = [], {}
    integration = len(trees) > 1
    for name, c in project.contracts.items():
        prov = c["provider"]
        involved = {prov["repository"], *c.get("consumers", {})}
        present = involved & set(trees)
        if not present:
            continue
        if present != involved:
            if integration:
                problems.append(f"contract {name}: integration does not check out {sorted(involved - present)}")
            continue
        provided = _version(trees[prov["repository"]], prov["file"])
        snapshot[name] = {"provider": provided, "consumers": {}}
        for repo, rel in c.get("consumers", {}).items():
            expected = _version(trees[repo], rel)
            snapshot[name]["consumers"][repo] = expected
            if not _compatible(provided, expected, c.get("match", "exact")):
                problems.append(f"contract {name}: {prov['repository']} provides {provided!r}, "
                                f"{repo} expects {expected!r}")
    return problems, snapshot
