"""Explicit task state machine. Every state change goes through `move`, which checks actor permission."""
from .util import Refused, iso

STATES = ("PLANNED", "READY", "CLAIMED", "RUNNING", "IMPLEMENTED", "AWAITING_VERIFICATION", "VERIFYING",
          "VERIFIED", "AWAITING_APPROVAL", "ACCEPTED", "COMPLETED", "BLOCKED", "FAILED", "INTERRUPTED",
          "CANCELLED")
O, A, R, W = "orchestrator", "agent", "reviewer", "owner"

TRANSITIONS = {
    ("PLANNED", "READY"): {O},
    ("READY", "PLANNED"): {O},
    ("READY", "CLAIMED"): {O, A},
    ("READY", "AWAITING_APPROVAL"): {O},          # HUMAN tasks
    ("CLAIMED", "RUNNING"): {O, A},
    ("CLAIMED", "READY"): {O, A},                 # released unused
    ("CLAIMED", "IMPLEMENTED"): {O},
    ("RUNNING", "IMPLEMENTED"): {O},              # only after handoff / execution validation
    ("RUNNING", "READY"): {O, A},
    ("IMPLEMENTED", "AWAITING_VERIFICATION"): {O},
    ("AWAITING_VERIFICATION", "VERIFYING"): {O, R},
    ("VERIFYING", "AWAITING_VERIFICATION"): {O},  # checks passed, independent review still owed
    ("VERIFYING", "VERIFIED"): {O},
    ("VERIFIED", "AWAITING_APPROVAL"): {O},
    ("VERIFIED", "ACCEPTED"): {O},
    ("AWAITING_APPROVAL", "ACCEPTED"): {O, W},
    ("ACCEPTED", "COMPLETED"): {O},
    ("FAILED", "READY"): {O, W},
    ("FAILED", "BLOCKED"): {O},
    ("BLOCKED", "READY"): {O, W},
    ("BLOCKED", "PLANNED"): {O, W},
    ("INTERRUPTED", "READY"): {O, W},
    # Exact-checkpoint revalidation failed (COR-01): the candidate must be verified again.
    ("VERIFIED", "AWAITING_VERIFICATION"): {O},
    ("AWAITING_APPROVAL", "AWAITING_VERIFICATION"): {O},
}
for _s in ("CLAIMED", "RUNNING", "VERIFYING", "AWAITING_VERIFICATION", "AWAITING_APPROVAL", "IMPLEMENTED"):
    TRANSITIONS.setdefault((_s, "FAILED"), {O})
    TRANSITIONS.setdefault((_s, "INTERRUPTED"), {O})
    TRANSITIONS.setdefault((_s, "BLOCKED"), {O})
for _s in ("PLANNED", "READY"):
    TRANSITIONS[(_s, "BLOCKED")] = {O, W}
for _s in STATES:
    if _s not in ("COMPLETED", "CANCELLED"):
        TRANSITIONS[(_s, "CANCELLED")] = {W, O}
# A trusted plan change invalidates earlier results.
for _s in ("IMPLEMENTED", "AWAITING_VERIFICATION", "VERIFIED", "AWAITING_APPROVAL", "ACCEPTED", "COMPLETED",
           "FAILED", "INTERRUPTED", "CANCELLED"):
    TRANSITIONS[(_s, "PLANNED")] = {O}


def move(store, task_id, to, actor=O, role=None, note=None, **fields):
    """A note (why a task stopped or failed) survives later moves until the work is implemented."""
    role = role or actor
    with store.tx() as c:
        row = c.execute("SELECT state FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise Refused(f"unknown task {task_id}")
        frm = row["state"]
        allowed = TRANSITIONS.get((frm, to))
        if allowed is None:
            raise Refused(f"task {task_id}: {frm} -> {to} is not a legal transition")
        if role not in allowed:
            raise Refused(f"task {task_id}: a {role} may not move {frm} -> {to}")
        if note is None and to in ("IMPLEMENTED", "VERIFIED", "ACCEPTED", "COMPLETED", "PLANNED"):
            note = ""
        fields.update(state=to, updated=iso())
        if note is not None:
            from .executor import known_secrets, redact
            note = redact(note, known_secrets())
            fields["note"] = note
        cols = ",".join(f"{k}=?" for k in fields)
        c.execute(f"UPDATE tasks SET {cols} WHERE id=?", (*fields.values(), task_id))
        store.event("state", actor, task_id, frm=frm, to=to, note=note or "")
