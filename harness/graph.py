"""Dependency graph: validation, phase edges, overlap ordering and satisfaction levels."""
from .util import globs_overlap

# How far a task has progressed, for comparing against a dependency kind.
LEVEL = {"IMPLEMENTED": 1, "AWAITING_VERIFICATION": 1, "VERIFYING": 1,
         "VERIFIED": 2, "AWAITING_APPROVAL": 2, "ACCEPTED": 3, "COMPLETED": 3}
NEEDED = {"implemented": 1, "verified": 2, "accepted": 3}


def edges(project, tid):
    """All prerequisites of a task: its own depends_on plus every task of prerequisite phases."""
    task = project.tasks[tid]
    out = {d["task"]: d["kind"] for d in task["depends_on"]}
    for phase in project.phases.get(task["phase"], {}).get("depends_on", []):
        for other, t in project.tasks.items():
            if t["phase"] == phase:
                out.setdefault(other, "verified")
    return out


def validate_graph(project):
    problems = []
    for pid, p in project.phases.items():
        for d in p["depends_on"]:
            if d not in project.phases:
                problems.append(f"phase {pid}: unknown phase dependency '{d}'")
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
