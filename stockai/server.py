"""Fortuna Capital HQ: dashboard, JSON API and the 24/7 autopilot loop. Standard library only.

Listens on 127.0.0.1 locally. On a public address (Railway) STOCKAI_PASSWORD is required.
"""
import hashlib
import hmac
import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import brain, broker, config, improve, knowledge, logic, orchestrator, portfolio, reflect, store

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".svg": "image/svg+xml"}
BUSY = {"job": None}
_job_lock = threading.Lock()

AGENTS = [  # id, name, room, one line (same team as agents/<id>/SOUL.md)
    ("orchestrator", "Atlas", "command", "Runs the cycle, decides what may execute, keeps you posted."),
    ("reviewer", "Sage", "command", "Judges predictions, retrains the brain, reflects, learns from online sources."),
    ("news-scout", "Iris", "research", "Reads the news per stock: tone and ESG controversies."),
    ("esg-analyst", "Verde", "research", "Guards the sustainable universe; penalises controversies."),
    ("quant-analyst", "Vector", "analysis", "Momentum, trend, volatility, drawdown; scores every stock."),
    ("portfolio-manager", "Aurelia", "portfolio", "Builds the target portfolio and proposes orders."),
    ("risk-manager", "Sentinel", "risk", "Veto: position, sector, cash, stop loss, ESG, data age."),
    ("trader", "Swift", "trading", "Sends approved orders to the broker; live money only with your yes."),
]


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
            elif now - st.get("last_knowledge", 0) > 12 * 3600:
                def kb():
                    knowledge.check()
                    knowledge.auto_learn()
                    st2 = store.load("state.json", {}) or {}
                    st2["last_knowledge"] = time.time()
                    store.save("state.json", st2)
                run_job("knowledge", kb)
        except Exception:
            traceback.print_exc()
        time.sleep(60)


def agents_now(inbox_n, proposed_n):
    cur = store.RUN["current"]
    runs = store.load("runs.json", []) or []
    last_text = {}
    for r in runs[-6:] + ([cur] if cur else []):
        for s in r["steps"]:
            last_text[s["agent"]] = (s["text"], s["t"])
    active = cur["steps"][-1]["agent"] if cur and cur["steps"] else None
    out = []
    for aid, name, room, line in AGENTS:
        status = "running" if aid == active else "idle"
        if status == "idle" and aid == "trader" and inbox_n:
            status = "blocked"
        if status == "idle" and aid == "reviewer" and proposed_n:
            status = "blocked"
        txt, t = last_text.get(aid, ("", None))
        out.append({"id": aid, "name": name, "room": room, "line": line, "status": status, "title": txt, "t": t})
    return out


def state():
    pf = store.load("portfolio.json", {}) or {}
    inbox = store.load("inbox.json", []) or []
    b = brain.load()
    news_db = store.load("news.json", {}) or {}
    feed = sorted(({**it, "ticker": tk} for tk, items in news_db.items() for it in items), key=lambda x: -x["t"])[:120]
    try:
        brk = broker.get()
        acc = brk.account()
        gate = orchestrator._gate(brk)
    except Exception as e:
        acc, gate = {"error": str(e), "positions": {}}, "refuse"
    st = store.load("state.json", {}) or {}
    imps = improve.all_()
    waiting = [o for o in inbox if o["status"] == "waiting_owner"]
    proposed = [i for i in imps if i["status"] == "proposed"]
    kb = knowledge.load()
    runs = (store.load("runs.json", []) or [])[-60:][::-1]
    if store.RUN["current"]:
        runs = [store.RUN["current"]] + runs
    bt = config.ROOT / "data-backtest" / "report.json"
    return {
        "metrics": orchestrator.metrics(),
        "account": acc,
        "equity": pf.get("equity", []) or store.load("alpaca_equity.json", []) or [],
        "trades": (pf.get("trades") or [])[-120:][::-1],
        "inbox": waiting,
        "orders_history": [o for o in inbox if o["status"] != "waiting_owner"][-60:][::-1],
        "last_cycle": store.load("last_cycle.json", {}) or {},
        "brain": {k: b.get(k) for k in ("version", "weights", "skill", "hit_rate", "ic_score", "samples", "lessons",
                                          "analysis", "beliefs", "updated")},
        "versions": store.load("brain_versions/index.json", []) or [],
        "improvements": imps[-300:][::-1],
        "reflections": (store.load("reflections.json", []) or [])[-200:][::-1],
        "drivers": reflect.driver_stats(),
        "knowledge": {"sources": kb["sources"], "items": kb["items"][:150], "learned_week": kb.get("learned_week", {})},
        "runs": runs,
        "agents": agents_now(len(waiting), len(proposed)),
        "journal": (store.load("journal.json", []) or [])[-400:][::-1],
        "news": feed,
        "settings": config.settings(),
        "busy": BUSY["job"],
        "ai": orchestrator.ai_ready(),
        "next_cycle": st.get("last_cycle", 0) + config.settings()["cycle_hours"] * 3600,
        "last_review": st.get("last_review"),
        "rebalance_in": (max(0, config.settings()["rebalance_days"] - portfolio._weekdays(st["last_rebalance"], store.now()))
                         if st.get("last_rebalance") else 0),
        "gate": gate,
        "backtest": json.loads(bt.read_text(encoding="utf-8")) if bt.exists() else None,
        "storage_warning": ("No Railway volume: every deploy starts with an empty portfolio. Add a volume at /data."
                            if os.environ.get("RAILWAY_ENVIRONMENT") and not os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
                            else None),
    }


def _token(pw):
    """Session cookie value: derived from the password, so changing the password signs everyone out."""
    return hashlib.sha256(("fortuna-capital:" + pw).encode()).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        pw = os.environ.get("STOCKAI_PASSWORD")
        if not pw:
            return True
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "stockai" and hmac.compare_digest(v, _token(pw)):
                return True
        return False

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), TYPES[".html"])
        if path.startswith("/static/"):
            f = (STATIC / path[len("/static/"):]).resolve()
            if STATIC in f.parents and f.is_file() and f.suffix in TYPES:
                return self._send(200, f.read_bytes(), TYPES[f.suffix])
            return self._send(404, {"error": "not found"})
        if not self._auth():
            return self._send(401, {"error": "password"})
        if path == "/api/state":
            return self._send(200, state())
        if path == "/api/logic":
            return self._send(200, logic.build())
        if path.startswith("/api/version/"):
            v = store.load(f"brain_versions/v{path.rsplit('/', 1)[-1]}.json")
            return self._send(200 if v else 404, v or {"error": "no such version"})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/login":
            pw = os.environ.get("STOCKAI_PASSWORD") or ""
            given = str(self._body().get("password", ""))
            if not pw or not hmac.compare_digest(given.encode(), pw.encode()):
                time.sleep(1)   # slow down guessing
                return self._send(401, {"error": "wrong password"})
            self.send_response(200)
            secure = "; Secure" if os.environ.get("RAILWAY_ENVIRONMENT") else ""
            self.send_header("Set-Cookie", f"stockai={_token(pw)}; Path=/; HttpOnly; SameSite=Strict; "
                                           f"Max-Age={30 * 86400}{secure}")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')
            return
        if not self._auth():
            return self._send(401, {"error": "password"})
        p = self.path.strip("/").split("/")
        if p == ["api", "cycle"]:
            return self._send(200, {"ok": run_job("cycle", lambda: orchestrator.cycle("owner"))})
        if p == ["api", "review"]:
            return self._send(200, {"ok": run_job("review", lambda: orchestrator.review("owner"))})
        if len(p) == 4 and p[:2] == ["api", "order"] and p[3] in ("approve", "reject"):
            return self._send(200, orchestrator.decide(p[2], p[3] == "approve"))
        if len(p) == 4 and p[:2] == ["api", "improvement"] and p[3] in ("approve", "dismiss"):
            it = improve.update(p[2], status="approved" if p[3] == "approve" else "dismissed", decided=store.now())
            if it:
                store.journal("result", "owner", f"{it['status']} improvement: {it['title']}")
            return self._send(200, {"ok": bool(it)})
        if p == ["api", "knowledge", "check"]:
            return self._send(200, {"ok": run_job("knowledge", lambda: knowledge.check(force=True))})
        if p == ["api", "knowledge", "source"]:
            b = self._body()
            if not b.get("url"):
                return self._send(400, {"error": "url needed"})
            return self._send(200, {"ok": run_job("knowledge", lambda: knowledge.add_source(
                b.get("name") or b["url"], b["url"], b.get("focus", "")))})
        if len(p) == 5 and p[:3] == ["api", "knowledge", "source"] and p[4] == "delete":
            knowledge.remove_source(p[3])
            return self._send(200, {"ok": True})
        if len(p) == 5 and p[:3] == ["api", "knowledge", "item"] and p[4] in ("learn", "skip"):
            if p[4] == "skip":
                knowledge.mark(p[3], "skipped")
                return self._send(200, {"ok": True})
            return self._send(200, knowledge.learn(p[3]))
        return self._send(404, {"error": "not found"})


def run(port=8790, host="127.0.0.1"):
    if host not in ("127.0.0.1", "localhost") and not os.environ.get("STOCKAI_PASSWORD"):
        raise SystemExit("Set STOCKAI_PASSWORD before listening on a public address")
    brain.load()
    threading.Thread(target=autopilot_loop, daemon=True).start()
    print(f"Fortuna Capital on http://{host}:{port}  (data: {config.data_dir()})")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
