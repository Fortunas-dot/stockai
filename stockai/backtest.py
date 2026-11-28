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
