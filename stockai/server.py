"""Fortuna Capital dashboard: one page, JSON API, and the 24/7 autopilot loop. Standard library only.

Listens on 127.0.0.1 only. For a public address set STOCKAI_PASSWORD first (the server refuses otherwise).
"""
import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import brain, broker, config, orchestrator, store

STATIC = Path(__file__).resolve().parent / "static"
BUSY = {"job": None}
_job_lock = threading.Lock()


def run_job(name, fn):
    with _job_lock:
        if BUSY["job"]:
            return False
        BUSY["job"] = name

    def go():
        try:
            fn()
        except Exception as e:
            store.journal("alert", "orchestrator", f"{name} failed: {e}")
            traceback.print_exc()
        finally:
            BUSY["job"] = None
    threading.Thread(target=go, daemon=True).start()
    return True


def autopilot_loop():
    while True:
        try:
            s = config.settings()
            st = store.load("state.json", {}) or {}
            now = time.time()
            if s["autopilot"] and now - st.get("last_cycle", 0) > s["cycle_hours"] * 3600:
                run_job("cycle", lambda: orchestrator.cycle("autopilot"))
            elif now - st.get("last_review", 0) > s["review_hours"] * 3600:
                run_job("review", lambda: orchestrator.review("autopilot"))
        except Exception:
            traceback.print_exc()
        time.sleep(60)


def state():
    pf = store.load("portfolio.json", {}) or {}
    inbox = store.load("inbox.json", []) or []
    b = brain.load()
    news_db = store.load("news.json", {}) or {}
    feed = sorted(({**it, "ticker": tk} for tk, items in news_db.items() for it in items), key=lambda x: -x["t"])[:80]
    try:
        brk = broker.get()
        acc = brk.account()
        gate = orchestrator._gate(brk)
    except Exception as e:
        acc, gate = {"error": str(e), "positions": {}}, "refuse"
    st = store.load("state.json", {}) or {}
    return {
        "metrics": orchestrator.metrics(),
        "account": acc,
        "equity": pf.get("equity", []) or store.load("alpaca_equity.json", []) or [],
        "trades": (pf.get("trades") or [])[-60:][::-1],
        "inbox": [o for o in inbox if o["status"] == "waiting_owner"],
        "proposals": [p for p in (store.load("proposals.json", []) or []) if p["status"] == "open"],
        "last_cycle": store.load("last_cycle.json", {}) or {},
        "brain": {k: b.get(k) for k in ("version", "weights", "skill", "hit_rate", "ic_score", "samples", "lessons")},
        "versions": store.load("brain_versions/index.json", []) or [],
        "journal": (store.load("journal.json", []) or [])[-250:][::-1],
        "news": feed,
        "settings": config.settings(),
        "busy": BUSY["job"],
        "next_cycle": st.get("last_cycle", 0) + config.settings()["cycle_hours"] * 3600,
        "gate": gate,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        pw = os.environ.get("STOCKAI_PASSWORD")
        if not pw:
            return True
        return self.headers.get("X-Password") == pw or f"pw={pw}" in (self.headers.get("Cookie") or "")

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        if not self._auth():
            return self._send(401, {"error": "password"})
        if self.path == "/api/state":
            return self._send(200, state())
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._auth():
            return self._send(401, {"error": "password"})
        p = self.path.strip("/").split("/")
        if p == ["api", "cycle"]:
            return self._send(200, {"ok": run_job("cycle", lambda: orchestrator.cycle("owner"))})
        if p == ["api", "review"]:
            return self._send(200, {"ok": run_job("review", lambda: orchestrator.review("owner"))})
        if len(p) == 4 and p[:2] == ["api", "order"] and p[3] in ("approve", "reject"):
            return self._send(200, orchestrator.decide(p[2], p[3] == "approve"))
        if len(p) == 4 and p[:2] == ["api", "proposal"] and p[3] in ("accept", "dismiss"):
            props = store.load("proposals.json", []) or []
            for pr in props:
                if pr["id"] == p[2]:
                    pr["status"] = "accepted" if p[3] == "accept" else "dismissed"
                    store.journal("lesson" if p[3] == "accept" else "result", "owner",
                                  f"{pr['status']} proposal: {pr['setting']} -> {pr['to']} ({pr['why']})")
            store.save("proposals.json", props)
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})


def run(port=8790, host="127.0.0.1"):
    if host not in ("127.0.0.1", "localhost") and not os.environ.get("STOCKAI_PASSWORD"):
        raise SystemExit("Set STOCKAI_PASSWORD before listening on a public address")
    brain.load()
    threading.Thread(target=autopilot_loop, daemon=True).start()
    print(f"Fortuna Capital on http://{host}:{port}  (data: {config.data_dir()})")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
