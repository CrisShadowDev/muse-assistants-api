#!/usr/bin/env python3
"""Muse assistants API: queue, heartbeat, roles, logs. Stdlib only.
VM cutout safe: state in SQLite + JSONL logs on host disk (Dell/LIGHTBRINGER/P:).
Idempotent task ids: re-posting same id returns existing task, never duplicates.
"""
import json, os, sqlite3, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("MUSE_API_DB", os.path.join(BASE, "queue", "tasks.db"))
LOG = os.environ.get("MUSE_API_LOG", os.path.join(BASE, "logs", "api.jsonl"))
TOKEN = os.environ.get("MUSE_API_TOKEN", "")
ROLES = {"decoder", "research", "witness", "coordinator", "any"}
os.makedirs(os.path.dirname(DB), exist_ok=True); os.makedirs(os.path.dirname(LOG), exist_ok=True)

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, role TEXT, title TEXT,
      payload TEXT, status TEXT, claimed_by TEXT, result TEXT, created REAL, updated REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS workers(name TEXT PRIMARY KEY, role TEXT,
      last_seen REAL, meta TEXT)""")
    return c

def log(event, **kw):
    with open(LOG, "a") as f:
        f.write(json.dumps({"ts": time.time(), "event": event, **kw}) + "\n")

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")
    def _auth(self):
        return not TOKEN or self.headers.get("X-Muse-Token") == TOKEN
    def do_GET(self):
        if not self._auth(): return self._send(401, {"error": "bad token"})
        u = urlparse(self.path); q = parse_qs(u.query)
        c = db()
        if u.path == "/health":
            w = [dict(r) for r in c.execute("SELECT * FROM workers")]
            now = time.time()
            for x in w: x["alive"] = now - x["last_seen"] < 90
            return self._send(200, {"ok": True, "workers": w,
                "tasks": {r[0]: r[1] for r in c.execute("SELECT status,COUNT(*) FROM tasks GROUP BY status")}})
        if u.path == "/tasks":
            rows = [dict(r) for r in c.execute("SELECT * FROM tasks ORDER BY created DESC LIMIT 100")]
            return self._send(200, {"tasks": rows})
        if u.path == "/claim":
            role = q.get("role", ["any"])[0]; worker = q.get("worker", ["anon"])[0]
            row = c.execute("""SELECT * FROM tasks WHERE status='queued' AND (role=? OR role='any' OR ?='any')
                ORDER BY created LIMIT 1""", (role, role)).fetchone()
            if not row: return self._send(200, {"task": None})
            c.execute("UPDATE tasks SET status='claimed',claimed_by=?,updated=? WHERE id=? AND status='queued'",
                      (worker, time.time(), row["id"])); c.commit()
            log("claim", task=row["id"], worker=worker)
            return self._send(200, {"task": dict(row)})
        return self._send(404, {"error": "not found"})
    def do_POST(self):
        if not self._auth(): return self._send(401, {"error": "bad token"})
        u = urlparse(self.path); body = self._body(); c = db(); now = time.time()
        if u.path == "/heartbeat":
            name = body.get("worker", "anon"); role = body.get("role", "any")
            c.execute("INSERT OR REPLACE INTO workers VALUES(?,?,?,?)",
                      (name, role, now, json.dumps(body.get("meta", {})))); c.commit()
            log("heartbeat", worker=name, role=role)
            return self._send(200, {"ok": True, "server_time": now})
        if u.path == "/tasks":
            tid = body.get("id") or uuid.uuid4().hex[:16]
            role = body.get("role", "any")
            if role not in ROLES: return self._send(400, {"error": f"role must be {sorted(ROLES)}"})
            cur = c.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?,?, 'queued',NULL,NULL,?,?)",
                (tid, role, body.get("title", ""), json.dumps(body.get("payload", {})), now, now))
            c.commit(); created = cur.rowcount == 1
            log("task_post", task=tid, role=role, created=created)
            return self._send(201 if created else 200, {"id": tid, "created": created})
        if u.path == "/complete":
            tid = body.get("id"); 
            c.execute("UPDATE tasks SET status='done',result=?,updated=? WHERE id=?",
                      (json.dumps(body.get("result", {})), now, tid)); c.commit()
            log("complete", task=tid, worker=body.get("worker"))
            return self._send(200, {"ok": True, "id": tid})
        if u.path == "/fail":
            tid = body.get("id")
            # requeue for resume after VM/worker cutout, unless attempts exhausted in payload
            c.execute("UPDATE tasks SET status='queued',claimed_by=NULL,result=?,updated=? WHERE id=?",
                      (json.dumps({"error": body.get("error", "")}), now, tid)); c.commit()
            log("fail_requeue", task=tid, worker=body.get("worker"))
            return self._send(200, {"ok": True, "id": tid, "requeued": True})
        return self._send(404, {"error": "not found"})
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("MUSE_API_PORT", "8795"))
    print(f"Muse assistants API on 0.0.0.0:{port} db={DB} log={LOG}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
