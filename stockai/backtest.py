"""Backtest on real prices (Yahoo, 5 years of daily closes): replays the whole team day by day.

Three results side by side, same universe, same period, same costs (fee + slippage of the paper broker):
- learning: the team as it runs live (brain retrains its weights from its own judged predictions)
- fixed:    the same team with the starting weights frozen (does the learning help?)
- benchmark: equal-weight buy-and-hold of the same sustainable universe (is the team worth it at all?)

Honest limits:
- No news: old headlines are not freely available, so news sentiment is 0 and no ESG controversies show up.
- The universe is today's list (hindsight: companies picked now, knowing they still exist and are big).
- The clock sits at 12:00 UTC each day, before the US open, so every decision uses yesterday's close only.
"""
import json
import os
import shutil
import statistics
import time

from . import config, market, store


def _run(name, years, every, learn):
    os.environ["STOCKAI_DIR"] = str(config.ROOT / "data-backtest" / name)
    shutil.rmtree(config.data_dir(), ignore_errors=True)
    config.data_dir()
    if not learn:
        config.DEFAULT_SETTINGS["learning_rate"] = 0.0
    from . import brain, orchestrator
    day0 = int(time.time() // 86400) * 86400 - int(years * 365) * 86400 + 12 * 3600
    d, last_day = 0, int(years * 365)
    while d <= last_day:
        store.CLOCK["t"] = day0 + d * 86400
        if time.gmtime(store.CLOCK["t"]).tm_wday < 5:
            orchestrator.cycle("backtest")
            orchestrator.review("backtest")
        d += every
    m = orchestrator.metrics()
    pf = store.load("portfolio.json", {}) or {}
    b = brain.load()
    store.CLOCK["t"] = None
    return {"metrics": m, "curve": pf.get("equity", []), "weights": b["weights"], "skill": b["skill"],
            "versions": b["version"], "start_t": day0}


def _bench_curve(tickers, curve, start_t):
    out = []
    for p in curve:
        rs = []
        for tk in tickers:
            a, b = market.price_on(tk, start_t), market.price_on(tk, p["t"])
            if a and b:
                rs.append(b / a)
        out.append(statistics.mean(rs) if rs else 1.0)
    return out


def _stats(values, days):
    """Total return, yearly return, max drawdown, volatility per year, Sharpe (no risk-free rate) from a value series."""
    if len(values) < 3:
        return {}
    rets = [values[i] / values[i - 1] - 1 for i in range(1, len(values))]
    per_year = 365 / (days / (len(values) - 1))
    peak, mdd = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    tot = values[-1] / values[0] - 1
    vol = statistics.pstdev(rets) * per_year ** 0.5
    cagr = (values[-1] / values[0]) ** (365 / days) - 1
    return {"total": round(tot, 4), "per_year": round(cagr, 4), "max_drawdown": round(mdd, 4),
            "volatility": round(vol, 4), "sharpe": round(statistics.mean(rets) * per_year / vol, 2) if vol else None}


def run(years=4.0, every=5):
    market.MODE.update({"demo": False, "range": "5y", "no_news": True})
    from . import universe
    tickers = universe.all_tickers()
    print(f"Backtest on real prices: {years} years, a cycle every {every} days, {len(tickers)} stocks")
    t0 = time.time()
    res = {"learning": _run("learning", years, every, True)}
    lr = config.DEFAULT_SETTINGS["learning_rate"]
    res["fixed"] = _run("fixed", years, every, False)
    config.DEFAULT_SETTINGS["learning_rate"] = lr
    days = years * 365
    curve = res["learning"]["curve"]
    bench = _bench_curve(tickers, curve, res["learning"]["start_t"])
    report = {"period": f"{curve[0]['day']} .. {curve[-1]['day']}" if curve else "", "years": years,
              "learning": _stats([p["equity"] for p in curve], days),
              "fixed": _stats([p["equity"] for p in res["fixed"]["curve"]], days),
              "benchmark": _stats(bench, days),
              "trades": {k: res[k]["metrics"]["trades"] for k in ("learning", "fixed")},
              "brain_versions": res["learning"]["versions"],
              "final_weights": res["learning"]["weights"], "skill": res["learning"]["skill"],
              "hit_rate": res["learning"]["metrics"]["hit_rate"], "runtime_s": round(time.time() - t0)}
    # per calendar year
    years_tbl = {}
    for i, p in enumerate(curve):
        y = p["day"][:4]
        years_tbl.setdefault(y, {"first": i})["last"] = i
    fixed_by_day = {p["day"]: p["equity"] for p in res["fixed"]["curve"]}
    rows = []
    prev = None
    for y, r in sorted(years_tbl.items()):
        i0 = prev if prev is not None else r["first"]
        i1 = r["last"]
        a0, a1 = curve[i0], curve[i1]
        f0, f1 = fixed_by_day.get(a0["day"]), fixed_by_day.get(a1["day"])
        rows.append({"year": y, "learning": round(a1["equity"] / a0["equity"] - 1, 4),
                     "fixed": round(f1 / f0 - 1, 4) if f0 and f1 else None,
                     "benchmark": round(bench[i1] / bench[i0] - 1, 4)})
        prev = i1
    report["per_year"] = rows
    out = config.ROOT / "data-backtest" / "report.json"
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return report


# ---------------------------------------------------------------------------------------------------------------
# Focus backtest: what if the team only ever deals with 4-5 stocks?
#  A. "Best 5": every cycle the team holds only its top 5 of the whole universe (concentrated, 20% each).
#  B. "Fixed 5": the team is given 5 stocks and only those (its research, signals and timing on just them),
#     compared with simply buying and holding the same 5. Which 5 matters a lot, and choosing them today would be
#     hindsight, so B is run on many random baskets plus the 5 highest ESG ratings: it shows whether the team's work
#     on a basket beats holding that basket, whatever the basket is.
# Deep company research by Claude cannot be backtested honestly: Claude already knows what happened in 2022-2026.

FOCUS_SETTINGS = {"max_holdings": 5, "max_position": 0.20, "max_sector": 0.40}


def _with(tickers, overrides, fn):
    from . import universe
    saved_t, saved_s = universe.all_tickers, dict(config.DEFAULT_SETTINGS)
    try:
        if tickers is not None:
            sub = {k: v for k, v in universe.UNIVERSE.items() if k in tickers}
            universe.all_tickers = lambda: dict(sub)
        config.DEFAULT_SETTINGS.update(overrides)
        return fn()
    finally:
        universe.all_tickers = saved_t
        config.DEFAULT_SETTINGS.clear()
        config.DEFAULT_SETTINGS.update(saved_s)


def _hold_curve(tickers, curve, start_t):
    vals = _bench_curve(tickers, curve, start_t)
    return vals


def run_focus(years=4.0, every=5, baskets=12, seed=7):
    import random
    market.MODE.update({"demo": False, "range": "5y", "no_news": True})
    from . import universe
    allt = sorted(universe.UNIVERSE)
    days = years * 365
    t0 = time.time()
    out = {"years": years, "every": every}
    print(f"Focus backtest on real prices, {years} years")

    # A: best 5 of the universe
    a = _with(None, FOCUS_SETTINGS, lambda: _run("focus-best5", years, every, True))
    curve = a["curve"]
    bench = _bench_curve(allt, curve, a["start_t"])
    out["best5"] = {"team": _stats([p["equity"] for p in curve], days), "universe_hold": _stats(bench, days),
                    "trades": a["metrics"]["trades"], "period": f"{curve[0]['day']} .. {curve[-1]['day']}"}
    print("A best-5:", out["best5"]["team"], "vs universe hold", out["best5"]["universe_hold"])

    # B: fixed baskets
    rnd = random.Random(seed)
    sets = [("top ESG", sorted(allt, key=lambda t: -universe.UNIVERSE[t][3])[:5])]
    sets += [(f"random {i + 1}", sorted(rnd.sample(allt, 5))) for i in range(baskets)]
    rows = []
    for name, tks in sets:
        r = _with(tks, dict(FOCUS_SETTINGS, max_position=0.25, max_sector=0.60, min_score=0.0),
                  lambda: _run("focus-" + name.replace(" ", ""), years, every, True))
        hold = _bench_curve(tks, r["curve"], r["start_t"])
        team = _stats([p["equity"] for p in r["curve"]], days)
        h = _stats(hold, days)
        rows.append({"basket": name, "tickers": tks, "team": team, "hold": h, "trades": r["metrics"]["trades"],
                     "edge": round(team["total"] - h["total"], 4)})
        print(f"B {name:10s} {','.join(tks):32s} team {team['total']:+.1%} (dd {team['max_drawdown']:.1%}) "
              f"hold {h['total']:+.1%} (dd {h['max_drawdown']:.1%}) edge {team['total'] - h['total']:+.1%}")
    out["fixed"] = rows
    edges = [r["edge"] for r in rows]
    out["fixed_summary"] = {"baskets": len(rows), "team_beat_hold": sum(1 for e in edges if e > 0),
                            "avg_edge": round(statistics.mean(edges), 4), "median_edge": round(statistics.median(edges), 4),
                            "avg_team_dd": round(statistics.mean(r["team"]["max_drawdown"] for r in rows), 4),
                            "avg_hold_dd": round(statistics.mean(r["hold"]["max_drawdown"] for r in rows), 4)}
    out["runtime_s"] = round(time.time() - t0)
    p = config.ROOT / "data-backtest" / "focus.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["fixed_summary"], indent=1))
    return out
