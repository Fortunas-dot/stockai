"""Hypothesis tests on 10 years of real prices (see research/HYPOTHESES.md for the pre-registered rules).

A small, fast portfolio backtester, separate from the agent simulation:
- decisions on the close of day t, trades on the close of day t+1 (no look-ahead)
- 0.10% cost on every euro traded
- every strategy is a function (day index) -> target weights; the engine handles drift, trading and costs
Run: python -m stockai research
"""
import json
import math
import statistics
import time

from . import config, market, store, universe

COST = 0.001
WARMUP = 260
OUT = config.ROOT / "research"


# ------------------------------------------------------------------------------------------------ data
def _fetch_adjusted(tk, since):
    """Daily closes adjusted for dividends and splits, from `since` (unix time) until now."""
    import urllib.request
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?period1={int(since)}"
           f"&period2={int(time.time())}&interval=1d")
    with urllib.request.urlopen(urllib.request.Request(url, headers=market.UA), timeout=30) as r:
        js = json.loads(r.read().decode("utf-8"))
    res = js["chart"]["result"][0]
    adj = res["indicators"]["adjclose"][0]["adjclose"]
    return [(t, round(c, 4)) for t, c in zip(res.get("timestamp") or [], adj) if c is not None]


DATASETS = {   # name: (cache file, fetch)
    "10y": ("prices10y.json", lambda tk: market._fetch_yahoo(tk, "10y")),
    "10y_adj": ("prices10y_adj.json", lambda tk: _fetch_adjusted(tk, time.time() - 10 * 365.25 * 86400)),
    "long_adj": ("prices2000_adj.json", lambda tk: _fetch_adjusted(tk, 946684800)),   # 1 Jan 2000
}


def load_prices(kind="10y"):
    name, fetch = DATASETS[kind]
    cache = config.ROOT / "data-research" / name
    cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists() and time.time() - cache.stat().st_mtime < 3 * 86400:
        raw = json.loads(cache.read_text(encoding="utf-8"))
    else:
        raw = {}
        for tk in universe.UNIVERSE:
            raw[tk] = fetch(tk)
            time.sleep(0.3)
        cache.write_text(json.dumps(raw), encoding="utf-8")
    days = sorted({time.strftime("%Y-%m-%d", time.gmtime(t)) for s in raw.values() for t, _ in s})
    idx = {d: i for i, d in enumerate(days)}
    P = {}
    for tk, s in raw.items():
        col = [None] * len(days)
        for t, c in s:
            col[idx[time.strftime("%Y-%m-%d", time.gmtime(t))]] = c
        last = None
        for i in range(len(col)):          # forward fill holidays / missing days
            if col[i] is None:
                col[i] = last
            else:
                last = col[i]
        first = next((i for i, c in enumerate(col) if c is not None), len(col))
        P[tk] = {"px": col, "first": first}
    return days, P


class Data:
    def __init__(self, kind="10y"):
        self.kind = kind
        self.days, self.P = load_prices(kind)
        self.n = len(self.days)
        self.tk = sorted(self.P)

    def px(self, tk, i):
        return self.P[tk]["px"][i]

    def avail(self, i):
        return [tk for tk in self.tk if i - self.P[tk]["first"] >= WARMUP and self.P[tk]["px"][i]]

    def ret(self, tk, i, back, skip=0):
        a, b = self.px(tk, i - back), self.px(tk, i - skip)
        return b / a - 1 if a and b else None

    def sma(self, tk, i, n):
        xs = self.P[tk]["px"][i - n + 1:i + 1]
        return sum(xs) / len(xs) if all(xs) else None

    def vol(self, tk, i, n=60):
        xs = self.P[tk]["px"][i - n:i + 1]
        r = [xs[k] / xs[k - 1] - 1 for k in range(1, len(xs))]
        return statistics.pstdev(r) * math.sqrt(252) if len(r) > 5 else None


# ------------------------------------------------------------------------------------------------ engine
def backtest(D, target_fn, every, start, end, band=0.02):
    """Returns daily equity list (start..end) and stats on trading."""
    hold, cash = {}, 1.0
    pending = None
    eq = []
    turnover = 0.0
    trades = 0
    for j in range(start, end + 1):
        if j > start:   # drift
            for tk in hold:
                a, b = D.px(tk, j - 1), D.px(tk, j)
                if a and b:
                    hold[tk] *= b / a
        E = cash + sum(hold.values())
        if pending is not None:   # execute yesterday's decision at today's close
            tgt = pending
            pending = None
            names = set(hold) | set(tgt)
            for tk in names:
                cur = hold.get(tk, 0.0)
                want = tgt.get(tk, 0.0) * E
                diff = want - cur
                if want == 0 and cur > 0 or abs(diff) > band * E:
                    hold[tk] = want
                    cash -= diff + abs(diff) * COST
                    turnover += abs(diff) / E
                    trades += 1
            hold = {k: v for k, v in hold.items() if v > 1e-9}
            E = cash + sum(hold.values())
        eq.append(E)
        if (j - start) % every == 0 and j < end:
            pending = target_fn(j)   # None = no trade
    years = (end - start) / 252
    return eq, {"turnover_per_year": round(turnover / years, 2), "trades": trades}


def stats(eq):
    r = [eq[i] / eq[i - 1] - 1 for i in range(1, len(eq))]
    yrs = len(r) / 252
    peak, mdd = eq[0], 0.0
    for v in eq:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    sd = statistics.pstdev(r)
    return {"total": round(eq[-1] / eq[0] - 1, 4), "cagr": round((eq[-1] / eq[0]) ** (1 / yrs) - 1, 4),
            "vol": round(sd * math.sqrt(252), 4), "sharpe": round(statistics.mean(r) / sd * math.sqrt(252), 3) if sd else None,
            "max_dd": round(mdd, 4)}


def halves(eq):
    m = len(eq) // 2
    return {"full": stats(eq), "half1": stats(eq[:m + 1]), "half2": stats(eq[m:])}


# ------------------------------------------------------------------------------------------------ strategies
def ew(D):
    return lambda i: {tk: 1 / len(a) for a in [D.avail(i)] for tk in a}


def trend_each(D, n=200):
    def f(i):
        a = D.avail(i)
        return {tk: 1 / len(a) for tk in a if D.px(tk, i) > (D.sma(tk, i, n) or 1e18)}
    return f


def market_filter(D, n=200):
    idx = [1.0]   # equal-weight index of available stocks, built with past data only
    for i in range(1, D.n):
        a = [tk for tk in D.avail(i - 1) if D.px(tk, i) and D.px(tk, i - 1)]
        idx.append(idx[-1] * (1 + (statistics.mean(D.px(tk, i) / D.px(tk, i - 1) - 1 for tk in a) if a else 0)))

    def f(i):
        on = idx[i] > sum(idx[i - n + 1:i + 1]) / n
        a = D.avail(i)
        return {tk: 1 / len(a) for tk in a} if on else {}
    return f


def low_vol(D):
    def f(i):
        inv = {tk: 1 / v for tk in D.avail(i) for v in [D.vol(tk, i)] if v}
        s = sum(inv.values())
        return {tk: x / s for tk, x in inv.items()}
    return f


def mom_12_1(D, k=8):
    def f(i):
        r = {tk: D.ret(tk, i, 252, 21) for tk in D.avail(i)}
        top = sorted((t for t in r if r[t] is not None), key=lambda t: -r[t])[:k]
        return {tk: 1 / len(top) for tk in top}
    return f


def reversal(D, k=8):
    def f(i):
        r = {tk: D.ret(tk, i, 21) for tk in D.avail(i)}
        low = sorted((t for t in r if r[t] is not None), key=lambda t: r[t])[:k]
        return {tk: 1 / len(low) for tk in low}
    return f


def team_score(D, k=12):
    """The team's score as in signals.py, starting weights, no news (news = 0)."""
    W = config.DEFAULT_WEIGHTS

    def z(vals):
        xs = [v for v in vals.values() if v is not None]
        mu, sd = statistics.mean(xs), statistics.pstdev(xs) or 1
        return {t: 0.0 if v is None else max(-1, min(1, (v - mu) / sd / 2.5)) for t, v in vals.items()}

    def f(i):
        a = D.avail(i)
        raw = {
            "momentum_3m": {t: D.ret(t, i, 63) for t in a},
            "momentum_1m": {t: D.ret(t, i, 21) for t in a},
            "trend": {t: D.px(t, i) / D.sma(t, i, 150) - 1 for t in a},
            "low_volatility": {t: -(D.vol(t, i) or 0) for t in a},
            "drawdown": {t: D.px(t, i) / max(D.P[t]["px"][i - 251:i + 1]) - 1 for t in a},
            "esg": {t: universe.UNIVERSE[t][3] for t in a},
        }
        sc = {t: 0.0 for t in a}
        for name, col in raw.items():
            zz = z(col)
            for t in a:
                sc[t] += W[name] * zz[t]
        top = sorted(a, key=lambda t: -sc[t])[:k]
        return {tk: 1 / len(top) for tk in top}
    return f


def single_stock(D, tk, start, end, stop=None, reentry=21):
    """Buy and hold one stock, optionally with a fixed stop loss below the entry price."""
    eq, inpos, entry, out_until, pend = [1.0], True, D.px(tk, start), -1, None
    for j in range(start + 1, end + 1):
        a, b = D.px(tk, j - 1), D.px(tk, j)
        r = b / a - 1 if inpos and a and b else 0.0
        v = eq[-1] * (1 + r)
        if pend == "sell":
            v *= 1 - COST
            inpos, out_until, pend = False, j + reentry, None
        elif pend == "buy":
            v *= 1 - COST
            inpos, entry, pend = True, b, None
        eq.append(v)
        if stop is not None:
            if inpos and b <= entry * (1 + stop):
                pend = "sell"
            elif not inpos and j >= out_until:
                pend = "buy"
    return eq


# ------------------------------------------------------------------------------------------------ run
def run(kind="10y", out="results.json"):
    D = Data(kind)
    start = next(i for i in range(D.n) if len(D.avail(i)) >= 10)
    end = D.n - 1
    print(f"{D.days[start]} .. {D.days[end]}: {end - start} trading days, {len(D.avail(end))} stocks at the end")
    res = {"period": [D.days[start], D.days[end]], "mid": D.days[start + (end - start) // 2], "tests": {}}

    def strat(name, fn, every):
        eq, tr = backtest(D, fn, every, start, end)
        res["tests"][name] = {**halves(eq), **tr, "every": every}
        h = res["tests"][name]
        print(f"{name:22s} CAGR {h['full']['cagr']:+.1%} Sharpe {h['full']['sharpe']} maxDD {h['full']['max_dd']:.1%} | "
              f"H1 S {h['half1']['sharpe']} DD {h['half1']['max_dd']:.1%} | H2 S {h['half2']['sharpe']} DD {h['half2']['max_dd']:.1%}"
              f" | turnover {tr['turnover_per_year']}/yr")
        return h

    base = strat("baseline_ew", ew(D), 21)
    strat("h1_trend_each", trend_each(D), 5)
    strat("h2_market_filter", market_filter(D), 5)
    strat("h4_low_vol", low_vol(D), 21)
    strat("h5_mom_12_1", mom_12_1(D), 21)
    strat("h6_reversal", reversal(D), 21)
    strat("h7_team_5d", team_score(D), 5)
    strat("h7_team_21d", team_score(D), 21)

    # H3 per stock: stop loss vs hold, each half separately
    mid = start + (end - start) // 2
    h3 = []
    for tk in D.tk:
        s0 = max(start, D.P[tk]["first"] + WARMUP)
        row = {"ticker": tk}
        for label, a, b in (("half1", s0, mid), ("half2", max(s0, mid), end)):
            if b - a < 200:
                continue
            hold = stats(single_stock(D, tk, a, b))
            stp = stats(single_stock(D, tk, a, b, stop=-0.15))
            row[label] = {"hold_sharpe": hold["sharpe"], "stop_sharpe": stp["sharpe"],
                          "hold_dd": hold["max_dd"], "stop_dd": stp["max_dd"]}
        h3.append(row)
    res["h3"] = h3

    # verdicts by the pre-registered rules
    T = res["tests"]
    v = {}

    def risk_rule(k):
        ok_dd = all(abs(T[k][h]["max_dd"]) <= 0.75 * abs(base[h]["max_dd"]) for h in ("half1", "half2"))
        ok_ret = T[k]["full"]["cagr"] >= base["full"]["cagr"] - 0.02
        return ok_dd and ok_ret, {"dd_ratio": [round(T[k][h]["max_dd"] / base[h]["max_dd"], 2) for h in ("half1", "half2")],
                                  "cagr_gap": round(T[k]["full"]["cagr"] - base["full"]["cagr"], 4)}

    def sharpe_rule(k):
        diffs = {h: round(T[k][h]["sharpe"] - base[h]["sharpe"], 3) for h in ("full", "half1", "half2")}
        return all(d > 0 for d in diffs.values()), diffs

    v["H1"] = risk_rule("h1_trend_each")
    v["H2"] = risk_rule("h2_market_filter")
    worse = {h: [r for r in h3 if h in r] for h in ("half1", "half2")}
    frac = {h: round(sum(1 for r in worse[h] if r[h]["stop_sharpe"] < r[h]["hold_sharpe"]) / len(worse[h]), 2)
            for h in worse}
    v["H3"] = (all(f >= 0.6 for f in frac.values()), {"share_of_stocks_where_stop_lowers_sharpe": frac})
    v["H4"] = sharpe_rule("h4_low_vol")
    v["H5"] = sharpe_rule("h5_mom_12_1")
    v["H6"] = sharpe_rule("h6_reversal")
    d7 = {h: round(T["h7_team_21d"][h]["sharpe"] - T["h7_team_5d"][h]["sharpe"], 3) for h in ("half1", "half2")}
    v["H7"] = (all(x >= 0 for x in d7.values()), {"sharpe_21d_minus_5d": d7})
    d8 = {h: round(T["h7_team_21d"][h]["sharpe"] - base[h]["sharpe"], 3) for h in ("half1", "half2")}
    v["H8"] = (any(abs(x) < 0.10 or x < 0 for x in d8.values()), {"team_minus_baseline_sharpe": d8})
    res["verdicts"] = {k: {"pass": ok, **info} for k, (ok, info) in v.items()}
    for k, x in res["verdicts"].items():
        print(k, "PASS" if x["pass"] else "FAIL", {a: b for a, b in x.items() if a != "pass"})
    OUT.mkdir(exist_ok=True)
    (OUT / out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


# ------------------------------------------------------------------------------------------------ round 2
def ew_index(D):
    idx = [1.0]
    for i in range(1, D.n):
        a = [tk for tk in D.avail(i - 1) if D.px(tk, i) and D.px(tk, i - 1)]
        idx.append(idx[-1] * (1 + (statistics.mean(D.px(tk, i) / D.px(tk, i - 1) - 1 for tk in a) if a else 0)))
    return idx


def buy_once(D):
    done = {"x": False}

    def f(i):
        if done["x"]:
            return None
        done["x"] = True
        return ew(D)(i)
    return f


def vol_target(D, target=0.12, n=60):
    idx = ew_index(D)

    def f(i):
        r = [idx[k] / idx[k - 1] - 1 for k in range(i - n + 1, i + 1)]
        v = statistics.pstdev(r) * math.sqrt(252)
        x = min(1.0, target / v) if v else 1.0
        a = D.avail(i)
        return {tk: x / len(a) for tk in a}
    return f


def faber(D, n=210):
    idx = ew_index(D)

    def f(i):
        a = D.avail(i)
        return {tk: 1 / len(a) for tk in a} if idx[i] > sum(idx[i - n + 1:i + 1]) / n else {}
    return f


def high52(D, k=8):
    def f(i):
        r = {tk: D.px(tk, i) / max(D.P[tk]["px"][i - 251:i + 1]) for tk in D.avail(i)}
        top = sorted(r, key=lambda t: -r[t])[:k]
        return {tk: 1 / len(top) for tk in top}
    return f


def halloween(D):
    def f(i):
        m = int(D.days[i][5:7])
        a = D.avail(i)
        return {tk: 1 / len(a) for tk in a} if (m >= 11 or m <= 4) else {}
    return f


def run2():
    out = {"datasets": {}, "verdicts": {}}
    periods = []
    for kind in ("10y_adj", "long_adj"):
        D = Data(kind)
        start = next(i for i in range(D.n) if len(D.avail(i)) >= 10)
        end = D.n - 1
        print(f"\n{kind}: {D.days[start]} .. {D.days[end]}, mid {D.days[start + (end - start) // 2]}")
        T = {}

        def go(name, fn, every):
            eq, tr = backtest(D, fn, every, start, end)
            T[name] = {**halves(eq), **tr}
            h = T[name]
            print(f"  {name:16s} CAGR {h['full']['cagr']:+.1%} Sharpe {h['full']['sharpe']} DD {h['full']['max_dd']:.1%} | "
                  f"h1 S {h['half1']['sharpe']} DD {h['half1']['max_dd']:.1%} | h2 S {h['half2']['sharpe']} DD {h['half2']['max_dd']:.1%}"
                  f" | to {tr['turnover_per_year']}")

        go("ew_21", ew(D), 21)
        go("ew_63", ew(D), 63)
        go("buy_once", buy_once(D), 21)
        for k in (5, 8, 12):
            go(f"top{k}", team_score(D, k), 21)
        go("vol_target", vol_target(D), 5)
        go("faber", faber(D), 21)
        go("high52", high52(D), 21)
        go("halloween", halloween(D), 5)
        out["datasets"][kind] = {"period": [D.days[start], D.days[end]], "mid": D.days[start + (end - start) // 2],
                                 "tests": T}
        for h in ("half1", "half2"):
            periods.append((kind, h, T))

    def rule(name, check):
        per = {f"{k}/{h}": check(T, h) for k, h, T in periods}
        return {"pass": all(ok for ok, _ in per.values()), "periods": {p: d for p, (_, d) in per.items()}}

    S = lambda T, n, h: T[n][h]["sharpe"]
    v = out["verdicts"]
    v["H9"] = rule("H9", lambda T, h: (S(T, "ew_63", h) >= S(T, "ew_21", h) - 0.01, round(S(T, "ew_63", h) - S(T, "ew_21", h), 3)))
    v["H10"] = rule("H10", lambda T, h: (S(T, "ew_21", h) > S(T, "buy_once", h), round(S(T, "ew_21", h) - S(T, "buy_once", h), 3)))
    v["H11"] = rule("H11", lambda T, h: (all(S(T, "ew_21", h) > S(T, f"top{k}", h) for k in (5, 8, 12)),
                                         {k: round(S(T, "ew_21", h) - S(T, f"top{k}", h), 3) for k in (5, 8, 12)}))
    v["H12"] = rule("H12", lambda T, h: (S(T, "vol_target", h) > S(T, "ew_21", h) and
                                         abs(T["vol_target"][h]["max_dd"]) < abs(T["ew_21"][h]["max_dd"]),
                                         {"sharpe": round(S(T, "vol_target", h) - S(T, "ew_21", h), 3),
                                          "dd": [T["vol_target"][h]["max_dd"], T["ew_21"][h]["max_dd"]]}))
    v["H13"] = rule("H13", lambda T, h: (abs(T["faber"][h]["max_dd"]) <= 0.75 * abs(T["ew_21"][h]["max_dd"]) and
                                         T["faber"][h]["cagr"] >= T["ew_21"][h]["cagr"] - 0.02,
                                         {"dd_ratio": round(T["faber"][h]["max_dd"] / T["ew_21"][h]["max_dd"], 2),
                                          "cagr_gap": round(T["faber"][h]["cagr"] - T["ew_21"][h]["cagr"], 4)}))
    v["H14"] = rule("H14", lambda T, h: (S(T, "high52", h) > S(T, "ew_21", h), round(S(T, "high52", h) - S(T, "ew_21", h), 3)))
    v["H15"] = rule("H15", lambda T, h: (S(T, "halloween", h) > S(T, "ew_21", h), round(S(T, "halloween", h) - S(T, "ew_21", h), 3)))
    print()
    for k, x in v.items():
        print(k, "PASS" if x["pass"] else "FAIL", x["periods"])
    print("\nRound 1 re-run on adjusted closes:")
    r1 = run("10y_adj", "results_adj.json")
    old = json.loads((OUT / "results.json").read_text(encoding="utf-8"))["verdicts"]
    out["round1_adjusted"] = {k: {"before": old[k]["pass"], "after": r1["verdicts"][k]["pass"]} for k in old}
    (OUT / "results-2.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print({k: x for k, x in out["round1_adjusted"].items()})
    return out
