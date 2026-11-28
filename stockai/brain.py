"""The portfolio brain: what the team believes works, with the evidence, and how it changes its mind.

Loop:
1. Every cycle each stock's score and signals go to the prediction ledger (with its sector).
2. After `horizon_days` the reviewer judges each prediction: the stock's return minus the universe average
   (excess return). The universe average itself is stored as the market regime (up or down market).
3. Analysis (specific, not one number): per signal its skill (IC), how sure we are (t-value), its recent skill and
   its skill in up vs down markets; per sector and per stock how well the scores worked.
4. Beliefs: plain sentences generated from that analysis, each with its evidence and strength.
5. Improvement: only signals with clear evidence (|t| >= 2) move. A new set of weights is first tested on the most
   recent judged predictions it was not trained on; it is adopted only when it beats the current weights there.
   Adopted or rejected, the attempt is written down as an improvement moment. Adopted changes are checked again
   later on new predictions ("held" / "did not hold").
"""
import math
import statistics
import uuid

from . import config, improve, market, store

BRAIN = "brain.json"
LEDGER = "predictions.json"
LABEL = {"momentum_3m": "3-month momentum", "momentum_1m": "1-month momentum", "trend": "trend vs 150-day average",
         "low_volatility": "low volatility", "drawdown": "distance from 1-year peak", "news_sentiment": "news tone",
         "esg": "ESG rating"}


def load():
    b = store.load(BRAIN)
    if not b:
        b = {"version": 1, "weights": dict(config.DEFAULT_WEIGHTS), "skill": {}, "updated": store.now(),
             "lessons": [], "hit_rate": None, "ic_score": None, "samples": 0, "analysis": {}, "beliefs": []}
        store.save(BRAIN, b)
        _save_version(b, "initial weights (the team's starting guess)")
    for k, v in config.DEFAULT_WEIGHTS.items():
        b["weights"].setdefault(k, v)
    b.setdefault("analysis", {})
    b.setdefault("beliefs", [])
    return b


def _save_version(b, why):
    idx = store.load("brain_versions/index.json", []) or []
    idx.append({"version": b["version"], "t": store.now(), "day": store.day(), "why": why,
                "weights": b["weights"], "hit_rate": b.get("hit_rate"), "ic_score": b.get("ic_score"),
                "samples": b.get("samples", 0)})
    store.save("brain_versions/index.json", idx)
    store.save(f"brain_versions/v{b['version']}.json", b)


def record_predictions(scored):
    led = store.load(LEDGER, []) or []
    t = store.now()
    batch = uuid.uuid4().hex[:8]
    for tk, s in scored.items():
        led.append({"id": uuid.uuid4().hex[:10], "batch": batch, "t": t, "day": store.day(), "ticker": tk,
                    "sector": s["meta"][1], "price": s["raw"]["_price"], "score": s["score"],
                    "signals": s["signals"], "judged": False})
    store.save(LEDGER, led[-20000:])
    return batch


def _corr(xs, ys):
    if len(xs) < 8:
        return None
    try:
        return statistics.correlation(xs, ys)
    except statistics.StatisticsError:
        return None


def _t(ic, n):
    if ic is None or n < 4 or abs(ic) >= 1:
        return None
    return ic * math.sqrt(n - 2) / math.sqrt(1 - ic * ic)


def _r(x, d=4):
    return None if x is None else round(x, d)


def _score(p, w):
    tot = sum(w.values()) or 1
    return sum(w[n] * p["signals"].get(n, 0.0) for n in w) / tot


def periods(matured, horizon_s):
    """Independent periods: whole prediction batches spaced at least one horizon apart, so no two periods share a
    single day of price movement. Predictions made every few days with a 20-day horizon overlap; counting them all
    as separate evidence made the brain see skill that was only noise (backtest, 28 Nov 2026)."""
    by = {}
    for p in matured:
        by.setdefault(p["batch"], []).append(p)
    out, last = [], None
    for rows in sorted(by.values(), key=lambda r: r[0]["t"]):
        if len(rows) >= 5 and (last is None or rows[0]["t"] - last >= horizon_s):
            out.append(rows)
            last = rows[0]["t"]
    return out


def _period_ic(pers, fn):
    """Mean of the per-period cross-sectional ICs, its t-value over periods, and the number of periods."""
    ics = []
    for rows in pers:
        ic = _corr5([fn(p) for p in rows], [p["excess"] for p in rows])
        if ic is not None:
            ics.append(ic)
    k = len(ics)
    if k < 2:
        return (ics[0] if ics else None), None, k
    m, sd = statistics.mean(ics), statistics.pstdev(ics)
    return m, (m / (sd / math.sqrt(k - 1)) if sd else None), k


def _corr5(xs, ys):
    if len(xs) < 5:
        return None
    try:
        return statistics.correlation(xs, ys)
    except statistics.StatisticsError:
        return None


def analyze(matured, weights):
    s = config.settings()
    pers = periods(matured, s["horizon_days"] * 86400)
    cut = int(len(pers) * 0.7)
    up = [r for r in pers if r[0].get("mkt", 0) > 0]
    down = [r for r in pers if r[0].get("mkt", 0) <= 0]
    sig = {}
    for name in weights:
        f = (lambda p, n=name: p["signals"].get(n, 0.0))
        ic, t, k = _period_ic(pers, f)
        rec, _, _ = _period_ic(pers[cut:], f)
        ic_up, _, k_up = _period_ic(up, f)
        ic_dn, _, k_dn = _period_ic(down, f)
        enough = k >= s["min_periods"]
        verdict = ("no data" if ic is None else "too early" if not enough else
                   "works" if t and t >= 2 else "hurts" if t and t <= -2 else "noise")
        sig[name] = {"ic": _r(ic), "t": _r(t, 2), "n": k, "n_pred": len(matured), "recent_ic": _r(rec),
                     "up_ic": _r(ic_up), "down_ic": _r(ic_dn), "n_up": k_up, "n_down": k_dn, "verdict": verdict}
    sectors = {}
    for p in matured:
        sectors.setdefault(p.get("sector", "?"), []).append(p)
    sec = {}
    for name, rows in sectors.items():
        ic = _corr([p["score"] for p in rows], [p["excess"] for p in rows])
        hits = [(p["score"] > 0) == (p["excess"] > 0) for p in rows if abs(p["score"]) > 0.05]
        sec[name] = {"ic": _r(ic), "n": len(rows), "hit": _r(sum(hits) / len(hits), 3) if hits else None}
    tick = {}
    by_t = {}
    for p in matured:
        by_t.setdefault(p["ticker"], []).append(p)
    for tk, rows in by_t.items():
        buys = [p["excess"] for p in rows if p["score"] >= s["min_score"]]
        hits = [(p["score"] > 0) == (p["excess"] > 0) for p in rows if abs(p["score"]) > 0.05]
        tick[tk] = {"n": len(rows), "hit": _r(sum(hits) / len(hits), 3) if hits else None,
                    "avg_excess": _r(statistics.mean(p["excess"] for p in rows)),
                    "buy_n": len(buys), "buy_avg_excess": _r(statistics.mean(buys)) if buys else None}
    ic_model, t_model, k = _period_ic(pers, lambda p: p["score"])
    rec_model, _, _ = _period_ic(pers[cut:], lambda p: p["score"])
    hits = [(p["score"] > 0) == (p["excess"] > 0) for p in matured if abs(p["score"]) > 0.05]
    return {"signals": sig, "sectors": sec, "tickers": tick, "periods": k,
            "model": {"ic": _r(ic_model), "t": _r(t_model, 2), "n": k, "n_pred": len(matured),
                      "hit": _r(sum(hits) / len(hits), 3) if hits else None, "recent_ic": _r(rec_model)}}


def beliefs(an, weights):
    """Plain sentences the team holds now, each with evidence and a strength."""
    out = []
    for name, a in an["signals"].items():
        if a["ic"] is None:
            continue
        lab = LABEL.get(name, name)
        ev = f"mean IC {a['ic']:+.3f}, t {(a['t'] or 0):+.1f} over {a['n']} independent periods"
        if a["verdict"] == "too early":
            txt, st = f"{lab}: too early to tell ({a['n']} of {config.settings()['min_periods']} periods)", "weak"
        elif a["verdict"] == "works":
            txt, st = f"{lab} predicts which stocks beat the rest", "strong" if a["t"] >= 3 else "moderate"
        elif a["verdict"] == "hurts":
            txt, st = f"{lab} points the wrong way: stocks high on it lag", "strong" if a["t"] <= -3 else "moderate"
        else:
            txt, st = f"{lab} shows no reliable edge yet", "weak"
        out.append({"area": "signal", "key": name, "text": txt, "strength": st, "evidence": ev,
                    "weight": weights.get(name)})
        if a["up_ic"] is not None and a["down_ic"] is not None and min(a["n_up"], a["n_down"]) >= 6 \
                and abs(a["up_ic"] - a["down_ic"]) >= 0.1:
            better = "rising" if a["up_ic"] > a["down_ic"] else "falling"
            out.append({"area": "regime", "key": name, "strength": "moderate",
                        "text": f"{lab} works better in {better} markets",
                        "evidence": f"IC up {a['up_ic']:+.3f} ({a['n_up']} periods) vs down {a['down_ic']:+.3f} ({a['n_down']} periods)"})
        if a["recent_ic"] is not None and a["ic"] is not None and a["n"] >= 10 and abs(a["recent_ic"] - a["ic"]) >= 0.1:
            out.append({"area": "change", "key": name, "strength": "weak",
                        "text": f"{lab} is {'getting stronger' if a['recent_ic'] > a['ic'] else 'fading'} lately",
                        "evidence": f"recent IC {a['recent_ic']:+.3f} vs all {a['ic']:+.3f}"})
    for sec, a in an["sectors"].items():
        if a["ic"] is not None and a["n"] >= 40 and abs(a["ic"]) >= 0.1:
            out.append({"area": "sector", "key": sec, "strength": "weak",   # pooled, overlapping: a hint, not proof
                        "text": f"our scores {'seem to work' if a['ic'] > 0 else 'seem to mislead'} in {sec}",
                        "evidence": f"score IC {a['ic']:+.3f}, hit rate {a['hit']}, {a['n']} overlapping predictions"})
    for tk, a in an["tickers"].items():
        if a["buy_n"] >= 8 and a["buy_avg_excess"] is not None and abs(a["buy_avg_excess"]) >= 0.02:
            good = a["buy_avg_excess"] > 0
            out.append({"area": "stock", "key": tk, "strength": "weak",
                        "text": f"when we like {tk} it {'tends to beat' if good else 'tends to lag'} the universe",
                        "evidence": f"{a['buy_n']} buy signals, avg excess {a['buy_avg_excess']:+.1%}"})
    order = {"strong": 0, "moderate": 1, "weak": 2}
    return sorted(out, key=lambda b: order[b["strength"]])


def review():
    """Judge matured predictions, analyse, maybe improve. Returns a summary dict."""
    s = config.settings()
    b = load()
    led = store.load(LEDGER, []) or []
    now = store.now()
    horizon = s["horizon_days"] * 86400
    batches = {}
    for p in led:
        if not p["judged"] and now - p["t"] >= horizon:
            batches.setdefault(p["batch"], []).append(p)
    judged_now = 0
    for rows in batches.values():
        fwd = {}
        for p in rows:
            later = market.price_on(p["ticker"], p["t"] + horizon)
            if later and p["price"]:
                fwd[p["id"]] = later / p["price"] - 1
        if len(fwd) < 3:
            continue
        avg = statistics.mean(fwd.values())
        for p in rows:
            if p["id"] in fwd:
                p.update({"ret": round(fwd[p["id"]], 5), "excess": round(fwd[p["id"]] - avg, 5), "mkt": round(avg, 5),
                          "judged": True})
                judged_now += 1
    store.save(LEDGER, led)
    store.step("reviewer", f"judged {judged_now} predictions that are {s['horizon_days']} days old")

    matured = [p for p in led if p.get("judged") and "excess" in p]
    summary = {"judged_now": judged_now, "samples": len(matured), "changed": False}
    if len(matured) < s["min_samples"]:
        summary["note"] = f"{len(matured)} judged predictions, need {s['min_samples']} before the brain can analyse"
        store.journal("review", "reviewer", summary["note"])
        return summary

    an = analyze(matured, b["weights"])
    b["analysis"] = an
    b["beliefs"] = beliefs(an, b["weights"])
    b.update({"skill": {n: a["ic"] for n, a in an["signals"].items()}, "ic_score": an["model"]["ic"],
              "hit_rate": an["model"]["hit"], "samples": len(matured), "updated": now})
    store.step("reviewer", f"analysed skill: model IC {an['model']['ic']}, hit rate {an['model']['hit']}, "
                           f"{len(b['beliefs'])} beliefs")
    _followups(led)

    # candidate weights. The starting weights are the prior; without clear evidence a signal drifts back to its
    # starting weight, not to zero. Clear evidence (|t| >= 2 over >= min_periods independent periods) moves it.
    old = dict(b["weights"])
    lr, floor, cap = s["learning_rate"], s["min_weight"], s["max_weight"]
    k = an["periods"]
    if k < s["min_periods"]:
        store.save(BRAIN, b)
        summary["note"] = (f"{k} independent periods judged, need {s['min_periods']} before any weight may move "
                           f"(about {s['min_periods'] * s['horizon_days'] // 30} months)")
        store.journal("review", "reviewer", summary["note"])
        return summary
    # learn from the older 70% of periods only; the newest 30% stay unseen for the test below
    pers = periods(matured, horizon)
    cut = int(len(pers) * 0.7)
    train, hold = pers[:cut], pers[cut:]
    target = {}
    for n in old:
        _, t, kt = _period_ic(train, lambda p, n=n: p["signals"].get(n, 0.0))
        base = config.DEFAULT_WEIGHTS.get(n, 0.1)
        t = t or 0.0
        target[n] = base * (1 + min(t, 4) / 4) if t >= 2 else base * max(0.0, 1 + max(t, -4) / 4) if t <= -2 else base
    tsum = sum(target.values())
    new = {n: (1 - lr) * old[n] + lr * (target[n] / tsum) for n in old}
    new = _normalise(new, floor, cap)
    moved = max(abs(new[n] - old[n]) for n in old)
    if moved < 0.01:
        store.save(BRAIN, b)
        summary["note"] = "evidence agrees with current weights"
        return summary

    # test on the newest 30% of independent periods, which the candidate was not learned from
    ic_old, _, _ = _period_ic(hold, lambda p: _score(p, old))
    ic_new, _, _ = _period_ic(hold, lambda p: _score(p, new))
    biggest = sorted(old, key=lambda n: -abs(new[n] - old[n]))[:3]
    change = "; ".join(f"{LABEL.get(n, n)} {old[n]:.0%}->{new[n]:.0%}" for n in biggest)
    ev = {"holdout_n": len(hold), "holdout_ic_before": _r(ic_old), "holdout_ic_after": _r(ic_new),
          "signals": {n: an["signals"][n] for n in biggest}, "periods": k}
    title = f"Reweight signals: {change}"
    hyp = ("Signals with clear skill (t >= 2 over independent periods) gain weight, signals that clearly hurt lose "
           "weight, the rest drift back to their starting weight.")
    ev["samples"] = len(matured)
    prev = next((i for i in reversed(improve.all_()) if i["title"] == title), None)
    if prev and prev["status"] == "rejected" and k - prev["evidence"].get("periods", 0) < 3:   # no new evidence yet
        store.save(BRAIN, b)
        summary["note"] = f"'{change}' was rejected on {prev['day']}; waiting for 3 more periods before testing again"
        return summary
    if ic_new is not None and len(hold) >= 4 and (ic_old is None or ic_new >= ic_old + 0.005):
        b["weights"] = new
        b["version"] += 1
        why = f"{change} (recent {len(hold)} periods: IC {ic_old or 0:+.3f} -> {ic_new:+.3f})"
        lesson = {"day": store.day(), "text": f"Adopted after a held-out test: {why}"}
        b["lessons"] = (b.get("lessons", []) + [lesson])[-60:]
        store.save(BRAIN, b)
        _save_version(b, why)
        improve.add(title, "weights", hyp, "adopted", "reviewer", ev, old, new)
        store.journal("change", "reviewer", f"brain v{b['version']}: {why}")
        store.step("reviewer", f"improvement adopted -> brain v{b['version']}")
        summary["changed"] = True
    else:
        store.save(BRAIN, b)
        improve.add(title, "weights", hyp, "rejected", "reviewer", ev, old, new)
        store.journal("lesson", "reviewer", f"Tested '{change}' on held-out data: not better "
                                            f"({ic_old or 0:+.3f} vs {ic_new or 0:+.3f}). Kept brain v{b['version']}.")
        store.step("reviewer", "improvement tested and rejected: not better on the recent periods")
    summary.update({"weights": b["weights"], "ic_score": b["ic_score"], "hit_rate": b["hit_rate"]})
    return summary


def _followups(led):
    """Did adopted weight changes hold on predictions made after they were adopted?"""
    s = config.settings()
    for it in improve.all_():
        if it["status"] != "adopted" or it["kind"] != "weights" or it.get("followup"):
            continue
        after = periods([p for p in led if p.get("judged") and "excess" in p and p["t"] > it["t"]],
                        s["horizon_days"] * 86400)
        if len(after) < 6:
            continue
        ic, _, k = _period_ic(after, lambda p: p["score"])
        held = ic is not None and ic > 0
        improve.update(it["id"], followup={"day": store.day(), "ic": _r(ic), "n": k, "held": held})
        store.journal("lesson", "reviewer", f"Follow-up on '{it['title']}': {'held' if held else 'did not hold'} "
                                            f"over {k} new independent periods (mean IC {ic or 0:+.3f})")


def _normalise(w, floor, cap):
    w = {n: max(floor, v) for n, v in w.items()}
    for _ in range(10):
        tot = sum(w.values())
        w = {n: v / tot for n, v in w.items()}
        over = [n for n, v in w.items() if v > cap]
        if not over:
            break
        w = {n: (cap if n in over else v) for n, v in w.items()}
    return {n: round(v, 4) for n, v in w.items()}
