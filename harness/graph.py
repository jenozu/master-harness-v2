"""Dependency graph: validation, phase edges, overlap ordering and satisfaction levels."""
from .util import globs_overlap

# How far a task has progressed, for comparing against a dependency kind.
LEVEL = {"IMPLEMENTED": 1, "AWAITING_VERIFICATION": 1, "VERIFYING": 1,
         "VERIFIED": 2, "AWAITING_APPROVAL": 2, "ACCEPTED": 3, "COMPLETED": 3}
NEEDED = {"implemented": 1, "verified": 2, "accepted": 3}


def edges(project, tid):
    """All prerequisites of a task: its own depends_on plus every task of prerequisite phases. An empty phase is
    transparent: ordering passes through it to the phases it depends on (QA03-F05), so a chain 1 -> 2 (empty)
    -> 3 still makes phase-3 tasks wait for phase 1."""
    task = project.tasks[tid]
    out = {d["task"]: d["kind"] for d in task["depends_on"]}
    seen, frontier = set(), list(project.phases.get(task["phase"], {}).get("depends_on", []))
    while frontier:
        phase = frontier.pop()
        if phase in seen:
            continue
        seen.add(phase)
        members = [other for other, t in project.tasks.items() if t["phase"] == phase]
        for other in members:
            out.setdefault(other, "verified")
        if not members:
            frontier += project.phases.get(phase, {}).get("depends_on", [])
    return out


def validate_graph(project):
    problems = []
    for pid, p in project.phases.items():
        for d in p["depends_on"]:
            if d not in project.phases:
                problems.append(f"phase {pid}: unknown phase dependency '{d}'")
    # The phase graph is validated on its own, before task expansion, so cycles through empty phases (and
    # self-dependencies) are rejected even when no task would reveal them.
    phase_cycle = find_cycle({pid: [d for d in p["depends_on"] if d in project.phases]
                              for pid, p in project.phases.items()})
    if phase_cycle:
        problems.append("phase dependency cycle: " + " -> ".join(phase_cycle))
        return problems
    graph = {}
    for tid in project.tasks:
        graph[tid] = []
        for dep, kind in edges(project, tid).items():
            if dep not in project.tasks:
                problems.append(f"task {tid}: missing dependency '{dep}'")
            elif kind not in NEEDED:
                problems.append(f"task {tid}: unknown dependency kind '{kind}'")
            else:
                graph[tid].append(dep)
    cycle = find_cycle(graph)
    if cycle:
        problems.append("dependency cycle: " + " -> ".join(cycle))
    return problems


def find_cycle(graph):
    state, stack = {}, []

    def visit(node):
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                return stack[stack.index(nxt):] + [nxt]
            if not state.get(nxt):
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return None

    for n in graph:
        if not state.get(n):
            found = visit(n)
            if found:
                return found
    return None


def unmet(project, states, tid):
    """[(dep, kind, current_state)] for prerequisites not yet satisfied."""
    out = []
    for dep, kind in edges(project, tid).items():
        level = LEVEL.get(states.get(dep), 0)
        if project.tasks[dep]["type"] == "HUMAN" and level < NEEDED["accepted"]:
            level = 0  # an unanswered human task satisfies nothing
        if level < NEEDED[kind]:
            out.append((dep, kind, states.get(dep, "PLANNED")))
    return out


def scopes_overlap(a, b):
    """Do two task specs write to overlapping files of the same repository?"""
    return a["repository"] == b["repository"] and any(
        globs_overlap(x, y) for x in a["files"] for y in b["files"])


def ancestors(project, tid):
    seen, todo = set(), list(edges(project, tid))
    while todo:
        d = todo.pop()
        if d not in seen and d in project.tasks:
            seen.add(d)
            todo += list(edges(project, d))
    return seen


def unordered_overlaps(project):
    """Task pairs that share files but have no dependency ordering (they will be serialised)."""
    ids = list(project.tasks)
    anc = {t: ancestors(project, t) for t in ids}
    return [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:]
            if scopes_overlap(project.tasks[a], project.tasks[b]) and a not in anc[b] and b not in anc[a]]
