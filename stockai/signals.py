"""Quant analyst + ESG analyst: turn prices, news and the ESG rating into signals, each scaled to -1..1.

Signals are cross-sectional (compared with the other stocks in the universe), so the score says
"better or worse than the rest right now", which is what the portfolio manager needs to rank.
"""
import math
import statistics

from . import market, news


def _ret(h, days):
    if len(h) <= days:
        return None
    return h[-1][1] / h[-1 - days][1] - 1


def raw_features(ticker, meta, news_items):
    h = market.history(ticker)
    if len(h) < 70:
        return None
    closes = [c for _, c in h]
    rets = [closes[i] / closes[i - 1] - 1 for i in range(max(1, len(closes) - 60), len(closes))]
    vol = statistics.pstdev(rets) * math.sqrt(252) if len(rets) > 5 else None
    n = min(len(closes), 150)
    sma = sum(closes[-n:]) / n
    peak = max(closes[-252:])
    sent, contro = news.features(news_items)
    esg_base = meta[3]
    return {
        "momentum_3m": _ret(h, 63),
        "momentum_1m": _ret(h, 21),
        "trend": closes[-1] / sma - 1,
        "low_volatility": -vol if vol is not None else None,
        "drawdown": closes[-1] / peak - 1,
        "news_sentiment": sent,
        "esg": esg_base - 0.6 * contro,
        "_price": closes[-1],
        "_price_t": h[-1][0],
        "_vol": vol,
        "_controversy": contro,
        "_esg_base": esg_base,
    }


def _zscale(values):
    """Rank-free robust scaling: z-score clipped to +-2.5, then /2.5 -> -1..1."""
    xs = [v for v in values.values() if v is not None]
    if len(xs) < 3:
        return {k: 0.0 for k in values}
    mu = statistics.mean(xs)
    sd = statistics.pstdev(xs) or 1.0
    return {k: (0.0 if v is None else max(-1.0, min(1.0, (v - mu) / sd / 2.5))) for k, v in values.items()}


def compute(tickers, news_db, weights):
    """Returns {ticker: {"signals": {name: -1..1}, "score": -1..1, "raw": {...}, "meta": (...)}}."""
    raws = {}
    for tk, meta in tickers.items():
        f = raw_features(tk, meta, news_db.get(tk, []))
        if f:
            raws[tk] = f
    names = [k for k in weights]
    scaled = {}
    for name in names:
        if name == "news_sentiment":   # already -1..1 and meaningful in absolute terms
            col = {tk: max(-1.0, min(1.0, f[name])) for tk, f in raws.items()}
        else:
            col = _zscale({tk: f.get(name) for tk, f in raws.items()})
        for tk, v in col.items():
            scaled.setdefault(tk, {})[name] = round(v, 4)
    total = sum(weights.values()) or 1.0
    out = {}
    for tk, sig in scaled.items():
        score = sum(weights[n] * sig.get(n, 0.0) for n in names) / total
        out[tk] = {"signals": sig, "score": round(score, 4), "raw": raws[tk], "meta": tickers[tk]}
    return out
