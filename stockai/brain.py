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


def analyze(matured, weights):
    s = config.settings()
    ex = [p["excess"] for p in matured]
    n = len(matured)
    cut = int(n * 0.7)
    up = [p for p in matured if p.get("mkt", 0) > 0]
    down = [p for p in matured if p.get("mkt", 0) <= 0]
    sig = {}
    for name in weights:
        ic = _corr([p["signals"].get(name, 0.0) for p in matured], ex)
        t = _t(ic, n)
        rec = _corr([p["signals"].get(name, 0.0) for p in matured[cut:]], [p["excess"] for p in matured[cut:]])
        ic_up = _corr([p["signals"].get(name, 0.0) for p in up], [p["excess"] for p in up])
        ic_dn = _corr([p["signals"].get(name, 0.0) for p in down], [p["excess"] for p in down])
        verdict = "no data" if ic is None else "works" if t and t >= 2 else "hurts" if t and t <= -2 else "noise"
        sig[name] = {"ic": _r(ic), "t": _r(t, 2), "n": n, "recent_ic": _r(rec), "up_ic": _r(ic_up), "down_ic": _r(ic_dn),
                     "n_up": len(up), "n_down": len(down), "verdict": verdict}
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
    ic_model = _corr([p["score"] for p in matured], ex)
    hits = [(p["score"] > 0) == (p["excess"] > 0) for p in matured if abs(p["score"]) > 0.05]
    return {"signals": sig, "sectors": sec, "tickers": tick,
            "model": {"ic": _r(ic_model), "t": _r(_t(ic_model, n), 2), "n": n,
                      "hit": _r(sum(hits) / len(hits), 3) if hits else None,
                      "recent_ic": _r(_corr([p["score"] for p in matured[cut:]], [p["excess"] for p in matured[cut:]]))}}


def beliefs(an, weights):
    """Plain sentences the team holds now, each with evidence and a strength."""
    out = []
    for name, a in an["signals"].items():
        if a["ic"] is None:
            continue
        lab = LABEL.get(name, name)
        ev = f"IC {a['ic']:+.3f}, t {a['t']:+.1f}, n {a['n']}"
        if a["verdict"] == "works":
            txt, st = f"{lab} predicts which stocks beat the rest", "strong" if a["t"] >= 3 else "moderate"
        elif a["verdict"] == "hurts":
            txt, st = f"{lab} points the wrong way: stocks high on it lag", "strong" if a["t"] <= -3 else "moderate"
        else:
            txt, st = f"{lab} shows no reliable edge yet", "weak"
        out.append({"area": "signal", "key": name, "text": txt, "strength": st, "evidence": ev,
                    "weight": weights.get(name)})
        if a["up_ic"] is not None and a["down_ic"] is not None and min(a["n_up"], a["n_down"]) >= 60 \
                and abs(a["up_ic"] - a["down_ic"]) >= 0.08:
            better = "rising" if a["up_ic"] > a["down_ic"] else "falling"
            out.append({"area": "regime", "key": name, "strength": "moderate",
                        "text": f"{lab} works better in {better} markets",
                        "evidence": f"IC up {a['up_ic']:+.3f} (n {a['n_up']}) vs down {a['down_ic']:+.3f} (n {a['n_down']})"})
        if a["recent_ic"] is not None and a["ic"] is not None and abs(a["recent_ic"] - a["ic"]) >= 0.08:
            out.append({"area": "change", "key": name, "strength": "weak",
                        "text": f"{lab} is {'getting stronger' if a['recent_ic'] > a['ic'] else 'fading'} lately",
                        "evidence": f"recent IC {a['recent_ic']:+.3f} vs all {a['ic']:+.3f}"})
    for sec, a in an["sectors"].items():
        if a["ic"] is not None and a["n"] >= 40 and abs(a["ic"]) >= 0.1:
            out.append({"area": "sector", "key": sec, "strength": "moderate",
                        "text": f"our scores {'work well' if a['ic'] > 0 else 'mislead'} in {sec}",
                        "evidence": f"score IC {a['ic']:+.3f}, hit rate {a['hit']}, n {a['n']}"})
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

    matured = [p for p in led if p.get("judged") and "excess" in p][-1500:]
    summary = {"judged_now": judged_now, "samples": len(matured), "changed": False}
    if len(matured) < s["min_samples"]:
        summary["note"] = f"{len(matured)} judged predictions, need {s['min_samples']} before the brain can learn"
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

    # candidate weights: only signals with clear evidence move
    old = dict(b["weights"])
    lr, floor, cap = s["learning_rate"], s["min_weight"], s["max_weight"]
    target = {}
    for n, a in an["signals"].items():
        target[n] = max(a["ic"], 0.0) if a["verdict"] == "works" else 0.0
    if sum(target.values()) == 0:
        store.save(BRAIN, b)
        store.journal("review", "reviewer", "no signal has clear evidence yet (|t| < 2): weights stay as they are")
        summary["note"] = "no clear evidence: weights unchanged"
        return summary
    tsum = sum(target.values())
    new = {n: (1 - lr) * old[n] + lr * (target[n] / tsum) for n in old}
    new = _normalise(new, floor, cap)
    moved = max(abs(new[n] - old[n]) for n in old)
    if moved < 0.01:
        store.save(BRAIN, b)
        summary["note"] = "evidence agrees with current weights"
        return summary

    # shadow test on the most recent 30% of judged predictions
    hold = matured[int(len(matured) * 0.7):]
    ex = [p["excess"] for p in hold]
    ic_old = _corr([_score(p, old) for p in hold], ex)
    ic_new = _corr([_score(p, new) for p in hold], ex)
    biggest = sorted(old, key=lambda n: -abs(new[n] - old[n]))[:3]
    change = "; ".join(f"{LABEL.get(n, n)} {old[n]:.0%}->{new[n]:.0%}" for n in biggest)
    ev = {"holdout_n": len(hold), "holdout_ic_before": _r(ic_old), "holdout_ic_after": _r(ic_new),
          "signals": {n: an["signals"][n] for n in biggest}}
    title = f"Reweight signals: {change}"
    hyp = "Signals with clear skill (|t| >= 2) deserve more weight; the rest drift to the floor."
    ev["samples"] = len(matured)
    prev = next((i for i in reversed(improve.all_()) if i["title"] == title), None)
    if prev and prev["status"] == "rejected" and \
            len(matured) - prev["evidence"].get("samples", 0) < s["min_samples"]:   # same idea, no new evidence yet
        store.save(BRAIN, b)
        summary["note"] = f"'{change}' was rejected on {prev['day']}; waiting for more evidence before testing again"
        return summary
    if ic_new is not None and (ic_old is None or ic_new >= ic_old + 0.002):
        b["weights"] = new
        b["version"] += 1
        why = f"{change} (held-out IC {ic_old or 0:+.3f} -> {ic_new:+.3f}, n {len(hold)})"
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
        store.step("reviewer", "improvement tested and rejected: not better on held-out data")
    summary.update({"weights": b["weights"], "ic_score": b["ic_score"], "hit_rate": b["hit_rate"]})
    return summary


def _followups(led):
    """Did adopted weight changes hold on predictions made after they were adopted?"""
    s = config.settings()
    for it in improve.all_():
        if it["status"] != "adopted" or it["kind"] != "weights" or it.get("followup"):
            continue
        after = [p for p in led if p.get("judged") and "excess" in p and p["t"] > it["t"]]
        if len(after) < s["min_samples"] * 2:
            continue
        ic = _corr([p["score"] for p in after], [p["excess"] for p in after])
        held = ic is not None and ic > 0
        improve.update(it["id"], followup={"day": store.day(), "ic": _r(ic), "n": len(after), "held": held})
        store.journal("lesson", "reviewer", f"Follow-up on '{it['title']}': {'held' if held else 'did not hold'} "
                                            f"on {len(after)} new predictions (IC {ic or 0:+.3f})")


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
