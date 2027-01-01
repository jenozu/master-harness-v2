"""Read-only local dashboard. Loopback only; every value is HTML-escaped."""
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import report

CSS = """body{font:14px/1.45 system-ui,sans-serif;margin:24px;max-width:1100px;color:#1c2230;background:#fff}
h1{margin:0 0 4px}h2{font-size:15px;margin:22px 0 6px}table{border-collapse:collapse;width:100%}
th,td{border:1px solid #d5d9e2;padding:4px 8px;text-align:left;vertical-align:top}th{background:#f3f5f9}
.bar{height:10px;background:#e5e8ef;border-radius:5px;overflow:hidden}.bar i{display:block;height:100%;background:#2b7a4b}
.COMPLETED,.completed{color:#1e6b3f}.BLOCKED,.FAILED,.blocked{color:#a32424}.AWAITING_APPROVAL{color:#8a5a00}
@media(prefers-color-scheme:dark){body{color:#e4e7ee;background:#14171d}th{background:#1f242e}th,td{border-color:#333a48}
.bar{background:#2a303c}.COMPLETED,.completed{color:#6fd29a}.BLOCKED,.FAILED,.blocked{color:#ff8a8a}
.AWAITING_APPROVAL{color:#f0c060}}"""


def _table(title, rows, columns, empty="None"):
    out = [f"<h2>{html.escape(title)}</h2>"]
    if not rows:
        return out[0] + f"<p>{html.escape(empty)}</p>"
    out.append("<table><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in columns) + "</tr>")
    for row in rows:
        cells = []
        for c in columns:
            v = row.get(c)
            v = ", ".join(map(str, v)) if isinstance(v, list) else "" if v is None else str(v)
            cls = f' class="{html.escape(v)}"' if c in ("state", "status") else ""
            cells.append(f"<td{cls}>{html.escape(v[:300])}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    return "".join(out) + "</table>"


def render(h):
    s = report.status(h)
    done, total = s["verified_completion"]["completed"], s["verified_completion"]["total"]
    ci = h.store.get_meta("last_ci_plan") or {}
    phases = [{"phase": k, **v} for k, v in s["phases"].items()]
    checkpoints = [t for t in s["tasks"] if t["head_sha"]]
    body = [
        f"<h1>{html.escape(s['project'])}</h1>",
        f"<p>{'PAUSED' if s['paused'] else 'Running or idle'} · configuration "
        f"{'trusted' if s['trusted'] else 'NOT trusted'} · owner key {html.escape(h.owner.fingerprint() or 'unbound')}"
        f" · generated {html.escape(s['generated'][:19])}Z</p>",
        f"<p><b>Verified and accepted: {done} of {total}</b> · implemented but not yet accepted: "
        f"{s['implemented_not_accepted']}"
        f"{' · <b>accepted but not verified for the current checkout: ' + html.escape(', '.join(s['accepted_but_unproven_now'])) + '</b>' if s['accepted_but_unproven_now'] else ''}"
        f"</p><div class=bar><i style='width:{100 * done / max(total, 1):.0f}%'></i></div>",
        _table("Decisions needed from you", s["approvals"], ["id", "task_id", "operation", "reason", "checkpoint"],
               "Nothing is waiting on you."),
        _table("Phases", phases, ["phase", "name", "status", "completed", "total"]),
        _table("Active agents", s["agents"], ["task_id", "agent_id", "role", "status", "branch", "expires_at"]),
        _table("Tasks and dependencies", s["tasks"], ["id", "title", "type", "state", "depends_on", "note"]),
        _table("Checkpoints", checkpoints, ["id", "branch", "base_sha", "head_sha"]),
        _table("Eligible next", [{"task": t} for t in s["ready"]], ["task"]),
        _table("Running commands", s["running_commands"], ["id", "task_id", "command_id", "started"]),
        _table("Failed or interrupted checks", s["failed_runs"], ["id", "task_id", "command_id", "status"]),
        _table("Recent handoffs", s["recent_handoffs"], ["task_id", "agent_id", "accepted", "reason", "created"]),
        _table("Verification evidence (exact checkpoints)", h.store.all(
            "SELECT task_id, substr(head_sha,1,12) head, verdict, run_ids, created FROM verifications "
            "ORDER BY id DESC LIMIT 30"), ["task_id", "head", "verdict", "run_ids", "created"],
               "No verification recorded yet."),
        _table("Hosted CI release gate", h.store.all(
            "SELECT task_id, substr(sha,1,12) sha, source, verdict, reasons, created FROM release_checks "
            "ORDER BY id DESC LIMIT 20"), ["task_id", "sha", "source", "verdict", "reasons", "created"],
               "No release checkpoint evaluated."),
        _table("Quarantined (kept for inspection)", h.store.all(
            "SELECT id, task_id, kind, detail, created FROM quarantine WHERE resolved IS NULL"),
               ["id", "task_id", "kind", "detail", "created"], "Nothing quarantined."),
        _table("Last CI impact plan (projection)", ci.get("checks", []), ["command", "reason", "evidence"],
               "Run `harness ci plan`."),
        _table("Measured locally", [{"metric": k, "value": v} for k, v in report.metrics(h).items()],
               ["metric", "value"]),
    ]
    return ("<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=10>"
            f"<meta name=viewport content='width=device-width'><title>{html.escape(s['project'])} · harness</title>"
            f"<style>{CSS}</style>" + "".join(body))


def server(h, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host not in ("127.0.0.1", "localhost") or self.path != "/":  # also blocks DNS rebinding
                self.send_error(404)
                return
            data = render(h).encode()
            h.store.close()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
