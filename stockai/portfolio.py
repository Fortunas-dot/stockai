"""Portfolio manager (proposes orders) and risk manager (checks every order, may trim or block it).

The risk manager plays the Verifier's role from the e-com team: nothing reaches the trader without its pass.
"""
import uuid

from . import config, store


def _sector(scored, tk, account_meta=None):
    s = scored.get(tk)
    return s["meta"][1] if s else (account_meta or {}).get(tk, "Unknown")


def _weekdays(t0, t1):
    """Trading days between two times, counted as weekdays (holidays ignored)."""
    import time as _t
    n, d = 0, int(t0 // 86400) + 1
    while d <= int(t1 // 86400):
        n += _t.gmtime(d * 86400).tm_wday < 5
        d += 1
    return n


def rebalance_due():
    """Rebuild the portfolio every `rebalance_days` trading days to keep costs low. (Research H7 first suggested
    an edge for trading less; with dividends included it did not hold, see research/RESULTS-2.md.) So the portfolio is only rebuilt every `rebalance_days` trading days; in between only the stop loss trades."""
    last = (store.load("state.json", {}) or {}).get("last_rebalance")
    return last is None or _weekdays(last, store.now()) >= config.settings()["rebalance_days"]


def propose(scored, account, rebalance=True):
    s = config.settings()
    eq = account["equity"]
    pos = account["positions"]
    orders = []
    # stop loss first: the rule beats any score, and it may act on any day
    stopped = set()
    for tk, p in pos.items():
        if p["avg_cost"] and p["price"] / p["avg_cost"] - 1 <= s["stop_loss"]:
            stopped.add(tk)
            orders.append(_order(tk, "sell", p["value"], f"stop loss: {p['price'] / p['avg_cost'] - 1:+.1%} vs cost",
                                 scored.get(tk, {}).get("score"), close_all=True))
    if not rebalance:
        store.journal("hypothesis", "portfolio-manager",
                      f"no rebalance today (every {s['rebalance_days']} trading days); {len(orders)} stop-loss orders")
        return orders, {}
    # selection: holdings stay while score >= sell_score (less churn), new names need min_score
    keep = [tk for tk in pos if tk not in stopped and tk in scored and scored[tk]["score"] >= s["sell_score"]]
    ranked = sorted((tk for tk in scored if tk not in stopped), key=lambda t: -scored[t]["score"])
    chosen = sorted(keep, key=lambda t: -scored[t]["score"])[: s["max_holdings"]]
    for tk in ranked:
        if len(chosen) >= s["max_holdings"]:
            break
        if tk not in chosen and scored[tk]["score"] >= s["min_score"]:
            chosen.append(tk)
    # target weights proportional to score (with a floor), capped per stock and per sector
    investable = 1 - s["cash_buffer"]
    raw = {tk: max(scored[tk]["score"], 0.0) + 0.05 for tk in chosen}
    tot = sum(raw.values()) or 1
    target = {tk: min(s["max_position"], investable * v / tot) for tk, v in raw.items()}
    by_sector = {}
    for tk, w in target.items():
        by_sector.setdefault(_sector(scored, tk), []).append(tk)
    for sec, tks in by_sector.items():
        sw = sum(target[t] for t in tks)
        if sw > s["max_sector"]:
            for t in tks:
                target[t] *= s["max_sector"] / sw
    # orders: sells for names that left, then resizes
    for tk, p in pos.items():
        if tk in stopped:
            continue
        if tk not in target:
            why = (f"score {scored[tk]['score']:+.2f} below sell line" if tk in scored
                   else "no longer in the universe or no data")
            orders.append(_order(tk, "sell", p["value"], why, scored.get(tk, {}).get("score"), close_all=True))
    for tk, w in target.items():
        cur = pos.get(tk, {}).get("value", 0.0)
        diff = w * eq - cur
        if abs(diff) < max(s["rebalance_band"] * eq, s["min_order"]):
            continue
        sc = scored[tk]["score"]
        if diff > 0:
            why = (f"{'add to' if cur else 'new position'}: score {sc:+.2f}, target {w:.1%}")
            orders.append(_order(tk, "buy", diff, why, sc))
        else:
            orders.append(_order(tk, "sell", -diff, f"trim to target {w:.1%} (score {sc:+.2f})", sc))
    for o in orders:   # the thesis: why we buy, kept with the position for the post-mortem
        if o["side"] == "buy":
            sig = scored[o["ticker"]]["signals"]
            o["thesis"] = {"day": store.day(), "score": o["score"],
                           "drivers": [{"signal": n, "value": v} for n, v in
                                       sorted(sig.items(), key=lambda x: -x[1])[:3] if v > 0]}
    orders.sort(key=lambda o: (o["side"] != "sell", -o["amount"]))
    store.journal("hypothesis", "portfolio-manager",
                  f"target portfolio: {len(target)} stocks, {len(orders)} orders proposed",
                  {"target": {k: round(v, 4) for k, v in target.items()}})
    return orders, target


def _order(tk, side, amount, why, score, close_all=False):
    return {"id": "o_" + uuid.uuid4().hex[:10], "t": store.now(), "day": store.day(), "ticker": tk, "side": side,
            "amount": round(float(amount), 2), "why": why, "score": score, "close_all": close_all,
            "status": "proposed"}


def check(orders, account, scored, equity_curve):
    """Risk manager. Returns the same orders with order['risk'] = {"ok": bool, "notes": [...]}; trims amounts."""
    s = config.settings()
    eq = account["equity"] or 1
    values = {tk: p["value"] for tk, p in account["positions"].items()}
    cash = account["cash"]
    halt = False
    if len(equity_curve) >= 2 and equity_curve[-2]["equity"]:
        chg = equity_curve[-1]["equity"] / equity_curve[-2]["equity"] - 1
        halt = chg <= s["daily_loss_halt"]
    now = store.now()
    count = 0
    for o in orders:
        notes = []
        ok = True
        tk = o["ticker"]
        sc = scored.get(tk)
        if count >= s["max_orders_per_cycle"]:
            ok, notes = False, [f"max {s['max_orders_per_cycle']} orders per cycle"]
        elif o["side"] == "sell":
            notes.append("sell: always allowed (reduces risk)")
            values[tk] = max(0.0, values.get(tk, 0) - o["amount"])
            cash += o["amount"]
        else:
            if halt:
                ok = False
                notes.append(f"equity fell {s['daily_loss_halt']:.0%} or more since yesterday: buys halted")
            if not sc:
                ok = False
                notes.append("no fresh analysis for this stock")
            else:
                age = (now - sc["raw"]["_price_t"]) / 86400
                if age > s["max_data_age_days"]:
                    ok = False
                    notes.append(f"price is {age:.0f} days old")
                if sc["raw"]["_controversy"] >= s["controversy_block"]:
                    ok = False
                    notes.append(f"ESG controversy {sc['raw']['_controversy']:.2f} in recent news")
            if ok:
                room_pos = s["max_position"] * eq - values.get(tk, 0)
                sec = _sector(scored, tk)
                sec_val = sum(v for t, v in values.items() if _sector(scored, t) == sec)
                room_sec = s["max_sector"] * eq - sec_val
                room_cash = cash - s["cash_buffer"] * eq
                amt = min(o["amount"], room_pos, room_sec, room_cash)
                if amt < s["min_order"]:
                    ok = False
                    notes.append("no room: position, sector or cash limit reached")
                else:
                    if amt < o["amount"] - 0.5:
                        notes.append(f"trimmed {o['amount']:.0f} -> {amt:.0f} to stay inside the limits")
                        o["amount"] = round(amt, 2)
                    values[tk] = values.get(tk, 0) + o["amount"]
                    cash -= o["amount"]
                    notes.append("within position, sector, cash and ESG limits")
        o["risk"] = {"ok": ok, "notes": notes}
        o["status"] = "approved_by_risk" if ok else "blocked"
        if ok:
            count += 1
    blocked = [o for o in orders if not o["risk"]["ok"]]
    store.journal("decision", "risk-manager",
                  f"{len(orders) - len(blocked)} orders passed, {len(blocked)} blocked",
                  {"blocked": [{"ticker": o["ticker"], "side": o["side"], "why": o["risk"]["notes"]} for o in blocked]})
    return orders
