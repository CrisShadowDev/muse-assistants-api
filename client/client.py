#!/usr/bin/env python3
"""Assistant client: heartbeat, claim, run handler stub, complete. Resume-safe.
State file remembers current task; on restart it re-reports/fails it for requeue.
Usage: MUSE_API_URL=http://HOST:8795 MUSE_WORKER=muse-2 MUSE_ROLE=decoder python3 client.py
"""
import json, os, time, urllib.request

URL = os.environ.get("MUSE_API_URL", "http://127.0.0.1:8795").rstrip("/")
WORKER = os.environ.get("MUSE_WORKER", "muse-assistant")
ROLE = os.environ.get("MUSE_ROLE", "any")  # decoder | research | witness
TOKEN = os.environ.get("MUSE_API_TOKEN", "")
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), f".state-{WORKER}.json")

def call(method, path, body=None):
    req = urllib.request.Request(URL + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"X-Muse-Token": TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())

def handle(task):
    """Replace with real work per role. Default: echo receipt, honest stub."""
    return {"worker": WORKER, "role": ROLE, "task": task["id"],
            "note": "stub handler: wire decoder/research/witness work here",
            "payload": json.loads(task.get("payload") or "{}")}

def main():
    # resume: if we died mid-task, requeue it
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE))
            if prev.get("task"):
                call("POST", "/fail", {"id": prev["task"], "worker": WORKER, "error": "worker restarted, requeue"})
                print("requeued interrupted task", prev["task"])
        except Exception as e:
            print("resume check failed (server down?):", e)
    while True:
        try:
            call("POST", "/heartbeat", {"worker": WORKER, "role": ROLE})
            got = call("GET", f"/claim?role={ROLE}&worker={WORKER}")
            task = got.get("task")
            if not task:
                time.sleep(10); continue
            json.dump({"task": task["id"]}, open(STATE, "w"))
            print("claimed", task["id"], task.get("title"))
            result = handle(task)
            call("POST", "/complete", {"id": task["id"], "worker": WORKER, "result": result})
            json.dump({"task": None}, open(STATE, "w"))
            print("done", task["id"])
        except Exception as e:
            print("loop error, retry in 15s:", e); time.sleep(15)

if __name__ == "__main__":
    main()
