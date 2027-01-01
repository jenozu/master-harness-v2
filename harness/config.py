"""Layer A: project configuration, command manifest and plan. All three are owner-trusted by hash.

Files live in <project>/.harness/ of the *control* checkout and are never read from a task worktree,
so an implementation agent cannot widen its own permissions.
"""
import os
import re
from pathlib import Path

from .util import ConfigError, inside, read_json, sha

TRUSTED_FILES = ("project.json", "commands.json", "plan.json")
TASK_TYPES = ("SCRIPT", "AGENT", "REVIEW", "HYBRID", "HUMAN")
DEP_KINDS = ("implemented", "verified", "accepted")
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
SHELLS = {"sh", "bash", "zsh", "dash", "fish", "cmd", "powershell", "pwsh", "env", "xargs", "sudo", "cd"}
INLINE = {"python": {"-c"}, "python3": {"-c"}, "py": {"-c"}, "node": {"-e", "--eval", "-p", "--print"},
          "perl": {"-e", "-E"}, "ruby": {"-e"}, "php": {"-r"}, "deno": {"eval"}, "bun": {"-e", "--eval"},
          "osascript": {"-e"}}
# Programs that fetch and run code named on the command line (indirect execution).
DOWNLOADERS = {"npx", "pnpx", "bunx", "uvx", "pipx", "curl", "wget"}
# git may only be used read-only by a manifest command: publishing, remote and config changes are refused.
GIT_READ_ONLY = {"status", "diff", "log", "show", "ls-files", "rev-parse", "grep", "describe", "blame",
                 "shortlog", "cat-file", "ls-tree", "diff-tree", "merge-base", "name-rev", "rev-list"}
# Variables that change which code a process loads; never set or passed through by a manifest.
DANGEROUS_ENV = re.compile(r"(?i)^(PATH|PATHEXT|LD_.*|DYLD_.*|PYTHONPATH|PYTHONSTARTUP|PYTHONHOME|NODE_OPTIONS"
                           r"|NODE_PATH|PERL5LIB|PERL5OPT|RUBYOPT|RUBYLIB|GIT_.*|SSH_.*|BASH_ENV|ENV|"
                           r"COMSPEC|PROMPT_COMMAND|HARNESS_.*)$")

DEFAULT_PROTECTED = [".harness/**", ".github/**", "harness.json", "**/.gitattributes"]
DEFAULT_LIMITS = {"max_agents": 3, "max_commands": 4, "lease_seconds": 3600, "max_attempts": 2,
                  "max_assignments": 200, "context_chars": 12000, "log_bytes": 5_000_000,
                  "max_continuations": 5, "resource_wait_seconds": 600}

COMMAND_DEFAULTS = {
    "purpose": "", "cwd": ".", "timeout": 600, "expect": [0], "env": {}, "env_passthrough": [],
    "network": False, "modifies_files": False, "requires_credentials": False, "resources": [],
    "outputs": [], "inputs": [], "pinned_files": [], "retries": 0, "infra_exit_codes": [],
    "tier": 1, "mandatory": True, "platforms": [], "scope": "task-worktree", "repository": "",
    # Remediation additions (spec section 9; resource_class adopted from Candidate B's CommandSpec).
    "resource_class": "local", "verification_method": "exit_code", "pin_scripts": True, "safe_path": True,
    "toolchain": [],  # extra programs (node, tsc, cargo...) whose binaries are fingerprinted into evidence keys
}
RESOURCE_CLASSES = ("local", "cpu-heavy", "memory-heavy", "exclusive", "network", "browser", "database")


def exe_name(arg: str) -> str:
    base = arg.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return re.sub(r"\.(exe|cmd|bat|ps1)$", "", base)


def command_problems(cid, c):
    out = []
    argv = c.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
        return [f"command {cid}: argv must be a non-empty list of strings"]
    if not ID_RE.fullmatch(cid):
        out.append(f"command {cid}: invalid id")
    name = exe_name(argv[0])
    if name == "{python}":  # the harness's own interpreter is still python (inline -c must be refused)
        name = "python"
    if name in SHELLS:
        out.append(f"command {cid}: '{argv[0]}' is a shell or wrapper; run the program or a reviewed script")
    if set(argv[1:]) & INLINE.get(re.sub(r"[\d.]+$", "", name) or name, set()):
        out.append(f"command {cid}: inline code is not allowed; put it in a script file")
    if name in DOWNLOADERS and not c.get("network"):
        out.append(f"command {cid}: '{argv[0]}' downloads and runs code; it needs network: true and owner "
                   "authorization")
    if name == "git":
        sub = next((a for a in argv[1:] if not a.startswith("-")), "")
        if sub not in GIT_READ_ONLY or any(a.startswith(("-c", "--exec-path", "--git-dir", "--work-tree"))
                                           for a in argv[1:]):
            out.append(f"command {cid}: git may only run read-only subcommands {sorted(GIT_READ_ONLY)}")
    for field in ("env", "env_passthrough"):
        names = c.get(field, {} if field == "env" else [])
        for n in (names if isinstance(names, (list, dict)) else []):
            if DANGEROUS_ENV.match(str(n)):
                out.append(f"command {cid}: {field} may not include '{n}' (it changes which code runs)")
    if c.get("resource_class", "local") not in RESOURCE_CLASSES:
        out.append(f"command {cid}: resource_class must be one of {RESOURCE_CLASSES}")
    if c.get("verification_method", "exit_code") != "exit_code":
        out.append(f"command {cid}: verification_method 'exit_code' is the only supported method")
    unknown = set(c) - set(COMMAND_DEFAULTS) - {"argv"}
    if unknown:
        out.append(f"command {cid}: unknown field(s) {sorted(unknown)}")
    cwd = str(c.get("cwd", ".")).replace("\\", "/")
    if os.path.isabs(cwd) or cwd.startswith("/") or ":" in cwd or ".." in cwd.split("/"):
        out.append(f"command {cid}: cwd must be a relative folder inside the repository")
    if not isinstance(c.get("timeout", 600), (int, float)) or c.get("timeout", 600) <= 0:
        out.append(f"command {cid}: timeout must be a positive number")
    if c.get("requires_credentials") and not c.get("env_passthrough"):
        out.append(f"command {cid}: requires_credentials needs env_passthrough naming the variables")
    return out


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.dir = self.root / ".harness"
        if not (self.dir / "project.json").is_file():
            raise ConfigError(f"no .harness/project.json under {self.root}; run `harness init`")
        self.load()

    def load(self):
        """Re-read the configuration. It is built on a shadow object and swapped in whole, so threads reading
        `repos`, `commands` or `tasks` concurrently never see a half-loaded configuration."""
        shadow = object.__new__(type(self))
        shadow.root, shadow.dir = self.root, self.dir
        shadow._load()
        self.__dict__.update(shadow.__dict__)

    def _load(self):
        cfg = read_json(self.dir / "project.json")
        cmds = read_json(self.dir / "commands.json")
        plan = read_json(self.dir / "plan.json")
        problems = []
        if cfg.get("schema_version") != 1:
            problems.append("project.json: schema_version must be 1")
        if not ID_RE.fullmatch(str(cfg.get("project_id", ""))):
            problems.append("project.json: project_id is required (letters, digits, . _ -)")
        self.id = cfg.get("project_id", "")
        self.config = cfg
        self.limits = {**DEFAULT_LIMITS, **cfg.get("limits", {})}
        self.repos = {}
        for name, r in (cfg.get("repositories") or {"main": {"path": "."}}).items():
            path = Path(r.get("path", "."))
            path = path if path.is_absolute() else (self.root / path)
            self.repos[name] = {"path": path.resolve(), "baseline": r.get("baseline", "HEAD")}
        self.commands = {}
        for cid, c in (cmds.get("commands") or {}).items():
            problems += command_problems(cid, c)
            if c.get("repository") and c["repository"] not in self.repos:
                problems.append(f"command {cid}: unknown repository '{c['repository']}'")
            self.commands[cid] = {**COMMAND_DEFAULTS, **c}
        self.components = cfg.get("components", {})
        self.ci = cfg.get("ci", {})
        self.shared_resources = cfg.get("shared_resources", {})
        self.preauthorized = cfg.get("approvals", {}).get("preauthorized", [])
        self.adapters = cfg.get("adapters", {})
        self.contracts = cfg.get("contracts", {})
        self.security = cfg.get("security", {})
        # Changes here need owner approval before acceptance, whatever the tests say (SEC-07).
        self.protected_paths = list(dict.fromkeys(DEFAULT_PROTECTED + list(self.security.get("protected_paths", []))))
        for i, p in enumerate(self.preauthorized):
            if not isinstance(p, dict) or not p.get("operation") or not p.get("target"):
                problems.append(f"approvals.preauthorized[{i}]: needs operation and target")
        if self.security.get("network_isolation", "best-effort") not in ("required", "best-effort", "off"):
            problems.append("security.network_isolation must be required, best-effort or off")
        self.phases = {}
        for p in plan.get("phases", []):
            if "id" not in p:
                problems.append("phase without an id")
                continue
            if str(p["id"]) in self.phases:  # QA03-F05: never silently replace a definition
                problems.append(f"phase {p['id']}: duplicate id")
            self.phases[str(p["id"])] = {"name": p.get("name", str(p["id"])),
                                         "depends_on": [str(d) for d in p.get("depends_on", [])]}
        self.tasks = {}
        for raw in plan.get("tasks", []):
            t = self._task(raw, problems)
            if t["id"] in self.tasks:
                problems.append(f"task {t['id']}: duplicate id")
            self.tasks[t["id"]] = t
        for name, comp in self.components.items():
            for c in comp.get("checks", []):
                if c not in self.commands:
                    problems.append(f"component {name}: unknown check '{c}'")
            for d in comp.get("depends_on", []):
                if d not in self.components:
                    problems.append(f"component {name}: unknown dependency '{d}'")
        from .graph import validate_graph
        from .contracts import validate_config
        problems += validate_graph(self)
        problems += validate_config(self)
        if problems:
            raise ConfigError("invalid project configuration:\n  " + "\n  ".join(problems))

    def _task(self, raw, problems):
        t = {"id": str(raw.get("id", "")), "phase": str(raw.get("phase", "")), "title": raw.get("title", ""),
             "type": str(raw.get("type", "AGENT")).upper(), "objective": raw.get("objective", ""),
             "scope": raw.get("scope", ""), "outputs": raw.get("outputs", []),
             "repository": raw.get("repository", next(iter(self.repos))),
             "repositories": raw.get("repositories", []), "files": raw.get("files", []),
             "resources": raw.get("resources", []), "capabilities": raw.get("capabilities", []),
             "verify": raw.get("verify", []), "acceptance": raw.get("acceptance", []),
             "approvals": raw.get("approvals", []), "review": bool(raw.get("review", raw.get("critical"))),
             "critical": bool(raw.get("critical")), "tier": raw.get("tier", 1),
             "complexity": raw.get("complexity", "standard"), "sources": raw.get("sources", []),
             "max_attempts": raw.get("max_attempts", self.limits["max_attempts"]),
             "escalate_when": raw.get("escalate_when", ""), "done_when": raw.get("done_when", ""),
             "release": bool(raw.get("release", False)), "estimate": raw.get("estimate", {}),
             "continuation_of": str(raw.get("continuation_of", "")),
             "resource_class": raw.get("resource_class", "local")}
        deps = []
        for d in raw.get("depends_on", []):
            d = {"task": d, "kind": "verified"} if not isinstance(d, dict) else d
            deps.append({"task": str(d.get("task")), "kind": d.get("kind", "verified")})
        t["depends_on"] = deps
        tid = t["id"]
        if t["release"]:
            # QA02-F4: a release checkpoint always gets every mandatory local check at the exact commit.
            if "tier" in raw and raw["tier"] != 4:
                problems.append(f"task {tid}: release: true requires tier 4 (got {raw['tier']})")
            t["tier"] = 4
        if not ID_RE.fullmatch(tid):
            problems.append(f"task '{tid}': invalid id")
        if t["type"] not in TASK_TYPES:
            problems.append(f"task {tid}: type must be one of {TASK_TYPES}")
        if t["phase"] not in self.phases:
            problems.append(f"task {tid}: unknown phase '{t['phase']}'")
        for repo in [t["repository"], *t["repositories"]]:
            if repo not in self.repos:
                problems.append(f"task {tid}: unknown repository '{repo}'")
        for c in t["verify"]:
            if c not in self.commands:
                problems.append(f"task {tid}: verify names unknown command '{c}'")
        if t["type"] == "SCRIPT" and not t["verify"]:
            problems.append(f"task {tid}: SCRIPT task needs verify commands")
        if t["type"] in ("AGENT", "HYBRID") and not t["files"]:
            problems.append(f"task {tid}: {t['type']} task needs a files scope")
        if t["type"] in ("AGENT", "HYBRID") and not t["verify"] and not t["review"]:
            problems.append(f"task {tid}: needs verify commands or review=true (nothing would check it)")
        for f in t["files"]:
            norm = str(f).replace("\\", "/")
            if norm.startswith("/") or ":" in norm or ".." in norm.split("/"):
                problems.append(f"task {tid}: file scope '{f}' must be repo-relative")
        return t

    def extra_forbidden_paths(self):
        """Folders a command's PATH must never include: repositories and their worktree roots."""
        out = []
        for r in self.repos.values():
            out += [r["path"], r["path"].parent / f"{r['path'].name}.worktrees"]
        out.append(self.root.parent / f"{self.root.name}.worktrees")
        return out

    def repo_path(self, name) -> Path:
        return self.repos[name]["path"]

    def trust_hash(self) -> str:
        """Hash of everything that grants permission to execute or accept."""
        parts = {f: read_json(self.dir / f) for f in TRUSTED_FILES}
        return sha(parts)

    def source(self, relative):
        return inside(self.root, relative)
