"""Tiny JSON store: every piece of state is one file in the workspace folder (per-customer friendly, like Fortuna HQ)."""
import json
import os
import threading
import time
from pathlib import Path

from . import config

_lock = threading.RLock()


def path(name):
    return config.data_dir() / name


def load(name, default=None):
    p = path(name)
    with _lock:
        if not p.exists():
            return default
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default


def save(name, obj):
    p = path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        os.replace(tmp, p)


def now():
    """Current time. The simulator moves the clock; everything else asks this function."""
    return CLOCK.get("t") or time.time()


CLOCK = {"t": None}


def day(t=None):
    return time.strftime("%Y-%m-%d", time.localtime(t if t is not None else now()))


def journal(kind, agent, text, data=None):
    """Team log: hypothesis / decision / trade / result / lesson / change / alert. Every agent writes here."""
    with _lock:
        log = load("journal.json", []) or []
        log.append({"t": now(), "day": day(), "kind": kind, "agent": agent, "text": text, "data": data or {}})
        save("journal.json", log[-3000:])


# ---------------------------------------------------------------------------------------------------------------
# Run log: every cycle / review is a run with one step per agent action (Operate › Agent work in the dashboard).
RUN = {"current": None}


def run_start(kind, reason=""):
    r = {"id": f"r_{int(now())}_{kind}", "kind": kind, "reason": reason, "t": now(), "day": day(),
         "wall": time.time(), "status": "running", "steps": []}
    RUN["current"] = r
    return r


def step(agent, text, status="done", data=None):
    """Record what an agent just did. The newest step's agent shows as 'working' in the office."""
    r = RUN["current"]
    if r is None:
        return
    prev = r["steps"][-1] if r["steps"] else None
    if prev and prev["status"] == "running":
        prev["status"] = "done"
        prev["ms"] = int((time.time() - prev["wall"]) * 1000)
    r["steps"].append({"agent": agent, "text": text, "status": status, "wall": time.time(), "t": now(),
                       "data": data or {}})


def run_end(status="done", summary=""):
    r = RUN["current"]
    if r is None:
        return
    step("orchestrator", summary or f"{r['kind']} {status}", "done")
    r.update({"status": status, "summary": summary, "ms": int((time.time() - r["wall"]) * 1000)})
    runs = load("runs.json", []) or []
    runs.append(r)
    save("runs.json", runs[-300:])
    RUN["current"] = None
