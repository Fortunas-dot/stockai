"""Orchestrator: runs the team in order and decides what may execute.

cycle():  news scout -> ESG + quant analysts (signals) -> prediction ledger -> portfolio manager -> risk manager
          -> trader (paper + autopilot: executes) or owner inbox (live money, or autopilot off: waits for a yes)
review(): reviewer judges old predictions, retrains the brain, and once a week asks Claude for lessons and
          playbook proposals (proposals go to the owner's inbox; nothing changes on its own).
"""
import statistics
import threading
import time

from . import brain, broker, config, market, news, portfolio, reflect, signals, store, universe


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
        store.run_start("cycle", reason)
        try:
            r = _cycle(reason)
            store.run_end("done" if r.get("ok") else "failed", r.get("message") or r.get("error", ""))
            return r
        except Exception as e:
            store.run_end("failed", f"cycle failed: {e}")
            raise


def _cycle(reason):
    t0 = time.time()
    s = config.settings()
    tickers = universe.all_tickers()
    store.journal("start", "orchestrator", f"cycle started ({reason}): {len(tickers)} stocks in the universe")
    _expire_inbox()
    store.step("news-scout", f"reading news for {len(tickers)} stocks", "running")
    news_db = news.scan(tickers)
    store.step("news-scout", f"news read: {sum(len(v) for v in news_db.values())} headlines in memory")
    store.step("quant-analyst", "computing signals and scores", "running")
    b = brain.load()
    scored = signals.compute(tickers, news_db, b["weights"])
    if not scored:
        store.journal("alert", "orchestrator", "no price data: cycle stopped")
        return {"ok": False, "error": "no price data"}
    brain.record_predictions(scored)
    top = sorted(scored, key=lambda t: -scored[t]["score"])[:3]
    store.step("quant-analyst", f"scored {len(scored)} stocks with brain v{b['version']}; top: {', '.join(top)}")
    flagged = [tk for tk, sc in scored.items() if sc["raw"]["_controversy"] >= 0.5]
    for tk in flagged:
        store.journal("alert", "esg-analyst",
                      f"{tk}: ESG controversy {scored[tk]['raw']['_controversy']:.2f} in the news, ESG score lowered")
    store.step("esg-analyst", f"ESG screen: {len(flagged)} controversies" + (f" ({', '.join(flagged)})" if flagged else ""))
    brk = broker.get()
    curve = brk.mark()
    account = brk.account()
    due = portfolio.rebalance_due()
    orders, target = portfolio.propose(scored, account, rebalance=due)
    if due:
        store.step("portfolio-manager", f"rebalance day: target {len(target)} stocks, {len(orders)} orders proposed")
    else:
        target = (store.load("last_cycle.json", {}) or {}).get("target", {})
        store.step("portfolio-manager", f"no rebalance (every {s['rebalance_days']} trading days): "
                                        f"{len(orders)} stop-loss orders")
    orders = portfolio.check(orders, account, scored, curve)
    nb = sum(1 for o in orders if not o["risk"]["ok"])
    store.step("risk-manager", f"{len(orders) - nb} orders passed, {nb} blocked")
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
    store.step("trader", f"{len(executed)} executed, {len(waiting)} waiting for the owner"
               + (" (live keys without live_trading: refused)" if gate == "refuse" else ""),
               "blocked" if waiting else "done")
    snap = {"t": store.now(), "day": store.day(), "weights": b["weights"], "brain_version": b["version"],
            "target": target, "orders": orders, "gate": gate,
            "scores": {tk: {"score": v["score"], "signals": v["signals"], "name": v["meta"][0], "sector": v["meta"][1],
                            "theme": v["meta"][2], "price": v["raw"]["_price"], "vol": v["raw"]["_vol"],
                            "controversy": v["raw"]["_controversy"], "esg_base": v["raw"]["_esg_base"]}
                       for tk, v in scored.items()}}
    store.save("last_cycle.json", snap)
    state = store.load("state.json", {}) or {}
    state["last_cycle"] = store.now()
    # the rebalance counts as done unless orders were cut off by the per-cycle cap (then the rest follows next cycle)
    capped = any("orders per cycle" in " ".join(o["risk"]["notes"]) for o in orders)
    if due and not capped:
        state["last_rebalance"] = store.now()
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
        if o["side"] == "sell" and f.get("avg_cost") and f.get("closed"):
            reflect.trade_postmortem(f)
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
    """Reviewer: judge + learn (brain), then reflect (daily, weekly). One run in the run log."""
    with TRADE_LOCK:
        store.run_start("review", reason)
        try:
            store.step("reviewer", "judging old predictions", "running")
            out = brain.review()
            brk = broker.get()
            curve = brk.mark()
            d = reflect.daily(brk.account(), curve)
            if d:
                store.step("reviewer", f"daily reflection: {d['return']:+.2%} vs universe {d['universe']:+.2%}")
            w = reflect.weekly(metrics())
            if w:
                store.step("reviewer", f"weekly reflection ({w['by']}): {len(w['lessons'])} lessons, "
                                       f"{len(w['proposals'])} proposals for the owner")
            state = store.load("state.json", {}) or {}
            state["last_review"] = store.now()
            store.save("state.json", state)
            store.run_end("done", out.get("note") or ("brain improved" if out.get("changed") else "review done"))
            return out
        except Exception as e:
            store.run_end("failed", f"review failed: {e}")
            raise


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


def ai_ready():
    from . import ai
    return ai.client() is not None
