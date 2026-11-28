"""Orchestrator: runs the team in order and decides what may execute.

cycle():  news scout -> ESG + quant analysts (signals) -> prediction ledger -> portfolio manager -> risk manager
          -> trader (paper + autopilot: executes) or owner inbox (live money, or autopilot off: waits for a yes)
review(): reviewer judges old predictions, retrains the brain, and once a week asks Claude for lessons and
          playbook proposals (proposals go to the owner's inbox; nothing changes on its own).
"""
import statistics
import threading
import time

from . import ai, brain, broker, config, market, news, portfolio, signals, store, universe


TRADE_LOCK = threading.RLock()   # a cycle and an owner approval never touch the account at the same time


def _gate(brk):
    """Who may press the button. Returns 'auto' or 'owner' or 'refuse'."""
    s = config.settings()
    live = getattr(brk, "live", False)
    if live and not s["live_trading"]:
        return "refuse"          # live keys but live trading not switched on in code: never trade
    if live or s["live_trading"]:
        return "owner"           # real money: every order needs the owner's yes
    return "auto" if s["autopilot"] else "owner"


def cycle(reason="schedule"):
    with TRADE_LOCK:
        return _cycle(reason)


def _cycle(reason):
    t0 = time.time()
    s = config.settings()
    tickers = universe.all_tickers()
    store.journal("start", "orchestrator", f"cycle started ({reason}): {len(tickers)} stocks in the universe")
    _expire_inbox()
    news_db = news.scan(tickers)
    b = brain.load()
    scored = signals.compute(tickers, news_db, b["weights"])
    if not scored:
        store.journal("alert", "orchestrator", "no price data: cycle stopped")
        return {"ok": False, "error": "no price data"}
    brain.record_predictions(scored)
    for tk, sc in scored.items():
        if sc["raw"]["_controversy"] >= 0.5:
            store.journal("alert", "esg-analyst",
                          f"{tk}: ESG controversy {sc['raw']['_controversy']:.2f} in the news, ESG score lowered")
    brk = broker.get()
    curve = brk.mark()
    account = brk.account()
    orders, target = portfolio.propose(scored, account)
    orders = portfolio.check(orders, account, scored, curve)
    gate = _gate(brk)
    executed, waiting = [], []
    for o in orders:
        if not o["risk"]["ok"]:
            continue
        if gate == "refuse":
            o["status"] = "refused"
            store.journal("alert", "trader", "live broker keys found but live_trading is off: no orders sent")
            continue
        if gate == "auto":
            _execute(brk, o)
            executed.append(o)
        else:
            o["status"] = "waiting_owner"
            waiting.append(o)
    if waiting:
        inbox = store.load("inbox.json", []) or []
        store.save("inbox.json", inbox + waiting)
    if executed:
        brk.mark()
    snap = {"t": store.now(), "day": store.day(), "weights": b["weights"], "brain_version": b["version"],
            "target": target, "orders": orders, "gate": gate,
            "scores": {tk: {"score": v["score"], "signals": v["signals"], "name": v["meta"][0], "sector": v["meta"][1],
                            "theme": v["meta"][2], "price": v["raw"]["_price"], "vol": v["raw"]["_vol"],
                            "controversy": v["raw"]["_controversy"], "esg_base": v["raw"]["_esg_base"]}
                       for tk, v in scored.items()}}
    store.save("last_cycle.json", snap)
    state = store.load("state.json", {}) or {}
    state["last_cycle"] = store.now()
    store.save("state.json", state)
    msg = (f"cycle done in {time.time() - t0:.1f}s: {len(scored)} scored, {len(executed)} executed, "
           f"{len(waiting)} waiting for the owner, {sum(1 for o in orders if not o['risk']['ok'])} blocked")
    store.journal("done", "orchestrator", msg)
    return {"ok": True, "message": msg, "executed": len(executed), "waiting": len(waiting)}


def _execute(brk, o):
    r = brk.submit(o)
    if r["ok"]:
        o["status"] = "executed"
        o["fill"] = r["fill"]
        f = r["fill"]
        pnl = f" (result {f['pnl']:+.2f})" if f.get("pnl") is not None else ""
        store.journal("trade", "trader", f"{o['side'].upper()} {o['ticker']} for {f.get('value', o['amount']):.2f}: "
                                         f"{o['why']}{pnl}", {"order": o["id"]})
    else:
        o["status"] = "failed"
        o["error"] = r.get("error")
        store.journal("alert", "trader", f"order {o['ticker']} {o['side']} failed: {r.get('error')}")
    return o


def _expire_inbox():
    inbox = store.load("inbox.json", []) or []
    changed = False
    for o in inbox:
        if o["status"] == "waiting_owner" and store.now() - o["t"] > 86400:
            o["status"] = "expired"
            changed = True
    if changed:
        store.save("inbox.json", inbox)


def decide(order_id, yes):
    with TRADE_LOCK:
        return _decide(order_id, yes)


def _decide(order_id, yes):
    """Owner approves or rejects an order from the inbox. An approved order is re-checked by the risk manager
    against the account as it is now, then executed."""
    inbox = store.load("inbox.json", []) or []
    o = next((x for x in inbox if x["id"] == order_id), None)
    if not o or o["status"] != "waiting_owner":
        return {"ok": False, "error": "order not waiting"}
    if not yes:
        o["status"] = "rejected"
        store.journal("result", "owner", f"rejected {o['side']} {o['ticker']}")
    else:
        brk = broker.get()
        if _gate(brk) == "refuse":
            return {"ok": False, "error": "live keys but live_trading is off"}
        tickers = universe.all_tickers()
        scored = signals.compute(tickers, store.load("news.json", {}) or {}, brain.load()["weights"])
        [o2] = portfolio.check([dict(o)], brk.account(), scored, brk.mark())
        if not o2["risk"]["ok"]:
            o["status"] = "blocked"
            o["risk"] = o2["risk"]
        else:
            o["amount"] = o2["amount"]
            store.journal("result", "owner", f"approved {o['side']} {o['ticker']} for {o['amount']:.2f}")
            _execute(brk, o)
            brk.mark()
    store.save("inbox.json", inbox)
    return {"ok": True, "order": o}


def review(reason="schedule"):
    s = config.settings()
    out = brain.review()
    state = store.load("state.json", {}) or {}
    state["last_review"] = store.now()
    # weekly reflection with Claude (optional)
    if s["ai_weekly_reflection"] and ai.available() and store.now() - state.get("last_reflection", 0) > 7 * 86400:
        week = [j for j in (store.load("journal.json", []) or []) if store.now() - j["t"] < 7 * 86400][-300:]
        ctx = {"journal": [{k: j[k] for k in ("day", "kind", "agent", "text")} for j in week],
               "brain": brain.load(), "metrics": metrics(), "settings": s,
               "playbook": (config.ROOT / "shared" / "learning" / "playbook.md").read_text(encoding="utf-8")}
        js = ai.reflect(ctx)
        if js:
            for l in js.get("lessons", [])[:8]:
                store.journal("lesson", "reviewer", l)
            props = store.load("proposals.json", []) or []
            for p in js.get("proposals", [])[:3]:
                p.update({"id": "p_" + str(int(store.now())) + str(len(props)), "day": store.day(), "status": "open"})
                props.append(p)
            store.save("proposals.json", props)
            state["last_reflection"] = store.now()
    store.save("state.json", state)
    return out


def metrics():
    """Portfolio result vs an equal-weight buy-and-hold of the same sustainable universe since the start."""
    brk = broker.get()
    try:
        acc = brk.account()
    except Exception as e:
        return {"error": str(e)}
    curve = (store.load("portfolio.json", {}) or {}).get("equity", []) if brk.name == "paper" else \
        (store.load("alpaca_equity.json", []) or [])
    start_cash = acc.get("start_cash") or (curve[0]["equity"] if curve else acc["equity"])
    start_t = acc.get("start") or (curve[0]["t"] if curve else store.now())
    bench = []
    for tk in universe.all_tickers():
        a = market.price_on(tk, start_t)
        b, _ = market.last_price(tk)
        if a and b:
            bench.append(b / a - 1)
    trades = (store.load("portfolio.json", {}) or {}).get("trades", [])
    closed = [t for t in trades if t.get("pnl") is not None]
    peak, mdd = 0, 0.0
    for p in curve:
        peak = max(peak, p["equity"])
        mdd = min(mdd, p["equity"] / peak - 1) if peak else mdd
    b = brain.load()
    return {
        "equity": round(acc["equity"], 2), "cash": round(acc["cash"], 2), "broker": acc.get("broker"),
        "return": round(acc["equity"] / start_cash - 1, 4) if start_cash else None,
        "benchmark": round(statistics.mean(bench), 4) if bench else None,
        "max_drawdown": round(mdd, 4), "trades": len(trades),
        "win_rate": round(sum(1 for t in closed if t["pnl"] > 0) / len(closed), 3) if closed else None,
        "holdings": len(acc["positions"]), "brain_version": b["version"], "hit_rate": b.get("hit_rate"),
        "ic_score": b.get("ic_score"), "samples": b.get("samples", 0), "since": store.day(start_t),
    }
