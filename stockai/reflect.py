"""Reflection: the reviewer looks back on its own decisions, in three rhythms.

- Trade post-mortem: every closed position. Why did we buy it (the thesis: score + strongest signals at entry),
  what happened (return, and return vs the universe over the same days), was the thesis right, what do we learn.
- Daily: what went well, what went wrong, what to watch tomorrow (from the account, trades, risk vetoes, brain).
- Weekly: the week in numbers plus, with a Claude key, Claude's lessons and up to 3 improvement proposals for the
  owner. Without a key the weekly reflection is written from the numbers alone.
"""
import statistics

from . import ai, brain, config, improve, market, store, universe

FILE = "reflections.json"


def _add(item):
    items = store.load(FILE, []) or []
    item.update({"t": store.now(), "day": store.day()})
    items.append(item)
    store.save(FILE, items[-1000:])
    return item


def _universe_return(t0, t1):
    rs = []
    for tk in universe.all_tickers():
        a, b = market.price_on(tk, t0), market.price_on(tk, t1)
        if a and b:
            rs.append(b / a - 1)
    return statistics.mean(rs) if rs else 0.0


def trade_postmortem(fill):
    th = fill.get("thesis") or {}
    opened = fill.get("opened") or fill["t"]
    days = max(0, round((fill["t"] - opened) / 86400))
    ret = fill["price"] / fill["avg_cost"] - 1 if fill.get("avg_cost") else 0.0
    uni = _universe_return(opened, fill["t"])
    excess = ret - uni
    verdict = "right" if excess > 0.01 else "wrong" if excess < -0.01 else "flat"
    drivers = th.get("drivers", [])
    dtxt = ", ".join(f"{brain.LABEL.get(d['signal'], d['signal'])} {d['value']:+.2f}" for d in drivers) or "unknown"
    exit_why = fill.get("why", "")
    if verdict == "right":
        lesson = f"The thesis held: {dtxt} led to {excess:+.1%} vs the universe in {days} days."
    elif verdict == "wrong":
        lesson = (f"The thesis failed: bought on {dtxt}, but {fill['ticker']} lagged the universe by "
                  f"{-excess:.1%} in {days} days. Exit: {exit_why}.")
    else:
        lesson = f"No edge either way: {fill['ticker']} moved with the universe ({excess:+.1%}) in {days} days."
    r = _add({"type": "trade", "ticker": fill["ticker"], "entry_day": store.day(opened), "days": days,
              "return": round(ret, 4), "universe": round(uni, 4), "excess": round(excess, 4), "pnl": fill.get("pnl"),
              "verdict": verdict, "thesis": th, "exit": exit_why, "lesson": lesson})
    store.journal("reflection", "reviewer", f"Post-mortem {fill['ticker']}: thesis {verdict}. {lesson}")
    return r


def driver_stats():
    """Which buy reasons turned out right: per signal that drove a buy, the closed trades and their excess."""
    stats = {}
    for r in store.load(FILE, []) or []:
        if r["type"] != "trade":
            continue
        for d in (r.get("thesis") or {}).get("drivers", [])[:2]:
            stats.setdefault(d["signal"], []).append(r["excess"])
    return {k: {"trades": len(v), "avg_excess": round(statistics.mean(v), 4),
                "right": round(sum(1 for x in v if x > 0.01) / len(v), 3)} for k, v in stats.items()}


def daily(account, curve):
    items = store.load(FILE, []) or []
    last = next((r for r in reversed(items) if r["type"] == "daily"), None)
    if last and last["day"] == store.day():
        return None
    t0 = last["t"] if last else (curve[0]["t"] if curve else store.now())
    eq0 = last["equity"] if last else (curve[0]["equity"] if curve else account["equity"])
    ret = account["equity"] / eq0 - 1 if eq0 else 0.0
    uni = _universe_return(t0, store.now())
    journal = [j for j in (store.load("journal.json", []) or []) if j["t"] > t0]
    trades = [j for j in journal if j["kind"] == "trade"]
    blocked = sum(len(j["data"].get("blocked", [])) for j in journal if j["agent"] == "risk-manager")
    pms = [r for r in items if r["type"] == "trade" and r["t"] > t0]
    movers = []
    for tk, p in account["positions"].items():
        a = market.price_on(tk, t0)
        if a:
            movers.append((p["price"] / a - 1, tk))
    movers.sort()
    well, wrong, nxt = [], [], []
    (well if ret >= uni else wrong).append(f"Portfolio {ret:+.2%} vs universe {uni:+.2%} since the last reflection.")
    if movers:
        well.append(f"Best holding: {movers[-1][1]} {movers[-1][0]:+.1%}.")
        if movers[0][0] < 0:
            wrong.append(f"Weakest holding: {movers[0][1]} {movers[0][0]:+.1%}.")
    for r in pms:
        (well if r["verdict"] == "right" else wrong).append(f"Closed {r['ticker']}: thesis {r['verdict']} ({r['excess']:+.1%}).")
    if blocked:
        nxt.append(f"The risk manager blocked {blocked} orders; check whether the limits cost return.")
    b = brain.load()
    strong = [x for x in b.get("beliefs", []) if x["strength"] == "strong"]
    if strong:
        nxt.append("Lean on: " + "; ".join(x["text"] for x in strong[:2]) + ".")
    weak = [x for x in b.get("beliefs", []) if x["area"] == "change"]
    if weak:
        nxt.append("Watch: " + "; ".join(x["text"] for x in weak[:2]) + ".")
    r = _add({"type": "daily", "equity": round(account["equity"], 2), "return": round(ret, 4), "universe": round(uni, 4),
              "trades": len(trades), "blocked": blocked, "went_well": well, "went_wrong": wrong, "next": nxt})
    store.journal("reflection", "reviewer", f"Daily reflection: {ret:+.2%} vs universe {uni:+.2%}, "
                                            f"{len(trades)} trades, {blocked} blocked")
    return r


def weekly(metrics):
    st = store.load("state.json", {}) or {}
    if store.now() - st.get("last_weekly", 0) < 7 * 86400:
        return None
    items = store.load(FILE, []) or []
    week = [r for r in items if store.now() - r["t"] < 7 * 86400]
    pms = [r for r in week if r["type"] == "trade"]
    right = sum(1 for r in pms if r["verdict"] == "right")
    b = brain.load()
    summary = (f"{len(pms)} positions closed this week, thesis right in {right}. Brain v{b['version']}, hit rate "
               f"{b.get('hit_rate')}, model IC {b.get('ic_score')}.")
    lessons, proposals, by = [], [], "numbers"
    if config.settings()["ai_weekly_reflection"] and ai.available():
        week_j = [j for j in (store.load("journal.json", []) or []) if store.now() - j["t"] < 7 * 86400][-300:]
        js = ai.reflect({"journal": [{k: j[k] for k in ("day", "kind", "agent", "text")} for j in week_j],
                         "post_mortems": pms, "beliefs": b.get("beliefs"), "analysis": b.get("analysis"),
                         "driver_stats": driver_stats(), "metrics": metrics, "settings": config.settings(),
                         "playbook": (config.ROOT / "shared" / "learning" / "playbook.md").read_text(encoding="utf-8")})
        if js:
            by = "claude"
            lessons = js.get("lessons", [])[:8]
            for p in js.get("proposals", [])[:3]:
                it = improve.add(f"{p['setting']} -> {p['to']}", "rule", p["why"], "proposed", "reviewer")
                proposals.append(it["id"])
    if not lessons:
        ds = driver_stats()
        good = [k for k, v in ds.items() if v["trades"] >= 3 and v["avg_excess"] > 0]
        bad = [k for k, v in ds.items() if v["trades"] >= 3 and v["avg_excess"] < 0]
        if good:
            lessons.append("Buys driven by " + ", ".join(brain.LABEL.get(k, k) for k in good) + " beat the universe on average.")
        if bad:
            lessons.append("Buys driven by " + ", ".join(brain.LABEL.get(k, k) for k in bad) + " lagged the universe on average.")
    for l in lessons:
        b["lessons"] = (b.get("lessons", []) + [{"day": store.day(), "text": l}])[-60:]
    store.save("brain.json", b)
    r = _add({"type": "weekly", "summary": summary, "lessons": lessons, "proposals": proposals, "by": by,
              "metrics": metrics})
    st["last_weekly"] = store.now()
    store.save("state.json", st)
    store.journal("reflection", "reviewer", f"Weekly reflection ({by}): {summary}")
    return r
