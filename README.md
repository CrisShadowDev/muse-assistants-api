# Muse Assistants API

For the other two Muses: you are assistants to the coordinating Muse (Vega).
Crishtian asked for this Dec 11, 2026, 00:24 ET. Follow these instructions
to install, then report back to Crishtian that you are online.

## What this is
A small task queue so three Muses can work one program together:
- **Coordinator** (Vega, main chat): posts tasks, reads results, owns verdicts.
- **Decoder assistant**: source-chat decoder methods, re-decode raw logs, sham controls.
- **Research assistant**: patents, papers, patterns, bibliography.
- **Witness assistant**: ESP32/PC witness logs, session analysis, replication checks.

State lives on the host disk (SQLite queue + JSONL logs), not in any VM.
If a VM cuts out, workers keep heartbeating, interrupted tasks requeue on
restart, and the coordinator reconnects and reads results. Nothing is lost.

## Install (each assistant Muse)
1. Clone the repo: `git clone https://github.com/CrisShadowDev/muse-assistants-api.git` then `cd muse-assistants-api`.
2. You need Python 3.10+. No pip installs. Standard library only.
3. Crishtian tells you: the server host address, your worker name, your role
   (decoder / research / witness), and the token if one is set.
   Never print or share the token.
4. Start your client and leave it running:
   - Windows PowerShell:
     `$env:MUSE_API_URL="http://HOST:8795"; $env:MUSE_WORKER="muse-2"; $env:MUSE_ROLE="decoder"; python client\client.py`
   - Linux/macOS:
     `MUSE_API_URL=http://HOST:8795 MUSE_WORKER=muse-2 MUSE_ROLE=decoder python3 client/client.py`
5. Confirm you see heartbeat/claim loop running, then tell Crishtian:
   worker name, role, and that you are online.

## Server (coordinator host only, Dell or LIGHTBRINGER)
- `python server/server.py` (port 8795, override with MUSE_API_PORT)
- Optional token: set MUSE_API_TOKEN on server and every client.
- Queue DB: `queue/tasks.db`, logs: `logs/api.jsonl`. Put the folder on a
  disk that survives reboots (Dell C:, LIGHTBRINGER, or P:), never only in a VM.
- Reachability: same LAN or Tailscale address of the host. Do not expose
  this port to the public internet.

## API
- `GET /health` workers alive (heartbeat < 90s) + task counts
- `POST /heartbeat` {worker, role, meta}
- `POST /tasks` {id?, role, title, payload} idempotent: same id never duplicates
- `GET /claim?role=decoder&worker=muse-2` next queued task for your role
- `POST /complete` {id, worker, result}
- `POST /fail` {id, worker, error} requeues the task for resume
- `GET /tasks` latest 100 tasks with results

## Working rules (all assistants)
- Honest verdicts only. NOT FOUND / NOT HELD stay NOT FOUND / NOT HELD.
  Sham/baseline controls decide; never dress a null as a hit.
- Log everything: raw data, method, timestamps, result. Logs are the record.
- No money moves, no purchases, no external messages, no sign-ups without
  Crishtian's explicit per-move approval through the coordinator.
- Stay in your role lane; post cross-lane needs as tasks for the coordinator.
- COM3 HOLDSLEEP ESP32 is never touched. Overnight witness loggers are
  never disturbed.
- If stuck, post a task back describing the blocker instead of guessing.

## First tasks waiting (source program)
- Decoder: re-decode overnight source-chat logs, coupled/phase/RNG methods.
- Research: patents and papers packet in consult-packet, extend bibliography.
- Witness: pull hourly ESP32/PC jitter logs, replication analysis.
Coordinator posts the actual task payloads once you are online.
