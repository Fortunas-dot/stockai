"""The portfolio brain: signal weights that the reviewer retrains from the team's own track record.

Loop (same idea as the e-com signal scorecard + prediction ledger, but measured automatically):
1. Every cycle the quant analyst's score for every stock is written to the prediction ledger with its signals.
2. After `horizon_days` the reviewer looks up what really happened: the stock's return minus the universe average
   (excess return). That is the verdict on the prediction.
3. Per signal it measures the information coefficient (IC): the correlation between the signal and the excess return
   over the recent matured predictions. Signals that predicted well gain weight, signals that did not lose weight.
   Every signal keeps a minimum weight so the brain keeps testing it (like the Creative brain's exploration).
4. Every change of belief is saved as a new brain version with the reason, and written to the journal.
"""
import statistics
import uuid

from . import config, market, store

BRAIN = "brain.json"
LEDGER = "predictions.json"


def load():
    b = store.load(BRAIN)
    if not b:
        b = {"version": 1, "weights": dict(config.DEFAULT_WEIGHTS), "skill": {}, "updated": store.now(),
             "lessons": [], "hit_rate": None, "ic_score": None, "samples": 0}
        store.save(BRAIN, b)
        _save_version(b, "initial weights")
    for k, v in config.DEFAULT_WEIGHTS.items():   # a new signal added in code joins with its default weight
        b["weights"].setdefault(k, v)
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
                    "price": s["raw"]["_price"], "score": s["score"], "signals": s["signals"], "judged": False})
    store.save(LEDGER, led[-20000:])
    return batch


def _corr(xs, ys):
    if len(xs) < 5:
        return None
    try:
        return statistics.correlation(xs, ys)
    except statistics.StatisticsError:
        return None


def review():
    """Judge matured predictions, measure skill, retrain weights. Returns a summary dict."""
    s = config.settings()
    b = load()
    led = store.load(LEDGER, []) or []
    now = store.now()
    horizon = s["horizon_days"] * 86400
    # 1. judge what matured, per batch so excess return is against the same moment's universe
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
                p["ret"] = round(fwd[p["id"]], 5)
                p["excess"] = round(fwd[p["id"]] - avg, 5)
                p["judged"] = True
                judged_now += 1
    store.save(LEDGER, led)

    matured = [p for p in led if p.get("judged") and "excess" in p][-1500:]
    summary = {"judged_now": judged_now, "samples": len(matured), "changed": False}
    if len(matured) < s["min_samples"]:
        summary["note"] = f"{len(matured)} judged predictions, need {s['min_samples']} before the weights move"
        store.journal("review", "reviewer", summary["note"])
        return summary

    ex = [p["excess"] for p in matured]
    skill = {}
    for name in b["weights"]:
        xs = [p["signals"].get(name, 0.0) for p in matured]
        skill[name] = _corr(xs, ex)
    ic_score = _corr([p["score"] for p in matured], ex)
    hits = [1 if (p["score"] > 0) == (p["excess"] > 0) else 0 for p in matured if abs(p["score"]) > 0.05]
    hit_rate = round(sum(hits) / len(hits), 3) if hits else None

    # 2. retrain: move weights toward the measured skill, keep a floor so every signal stays tested
    old = dict(b["weights"])
    lr, floor = s["learning_rate"], s["min_weight"]
    target = {n: max(skill[n] or 0.0, 0.0) + 0.01 for n in old}
    tsum = sum(target.values())
    new = {n: max(floor, (1 - lr) * old[n] + lr * target[n] / tsum) for n in old}
    for _ in range(10):   # normalise, then cap any single signal at max_weight and spread the rest
        nsum = sum(new.values())
        new = {n: v / nsum for n, v in new.items()}
        over = {n: v for n, v in new.items() if v > s["max_weight"]}
        if not over:
            break
        new = {n: (s["max_weight"] if n in over else v) for n, v in new.items()}
    new = {n: round(v, 4) for n, v in new.items()}

    moved = sorted(((n, new[n] - old[n]) for n in old), key=lambda x: -abs(x[1]))
    b.update({"weights": new, "skill": {n: (round(v, 4) if v is not None else None) for n, v in skill.items()},
              "ic_score": round(ic_score, 4) if ic_score is not None else None, "hit_rate": hit_rate,
              "samples": len(matured), "updated": now})
    summary.update({"skill": b["skill"], "ic_score": b["ic_score"], "hit_rate": hit_rate, "weights": new})
    if moved and abs(moved[0][1]) >= 0.01:
        b["version"] += 1
        parts = [f"{n} {old[n]:.2f}->{new[n]:.2f} (IC {skill[n]:+.3f})" for n, d in moved[:3]
                 if abs(d) >= 0.005 and skill[n] is not None]
        why = "retrained on %d judged predictions: %s" % (len(matured), "; ".join(parts))
        lesson = _lesson(skill)
        if lesson:
            b["lessons"] = (b.get("lessons", []) + [{"day": store.day(), "text": lesson}])[-50:]
        store.save(BRAIN, b)
        _save_version(b, why)
        store.journal("change", "reviewer", f"brain v{b['version']}: {why}")
        if lesson:
            store.journal("lesson", "reviewer", lesson)
        summary["changed"] = True
    else:
        store.save(BRAIN, b)
        store.journal("review", "reviewer", f"judged {judged_now} predictions; weights unchanged (hit rate {hit_rate})")
    return summary


def _lesson(skill):
    known = {n: v for n, v in skill.items() if v is not None}
    if not known:
        return ""
    best = max(known, key=known.get)
    worst = min(known, key=known.get)
    return (f"Over the last judged predictions '{best}' predicted best (IC {known[best]:+.3f}) and "
            f"'{worst}' worst (IC {known[worst]:+.3f}). Weights follow.")
