"""Market data: daily closes. Live = Yahoo Finance chart endpoint (free, no key). Demo = synthetic prices (offline).

history(ticker) -> [(unix_time, close), ...] oldest first, never later than the store clock (so the simulator
cannot peek into the future).
"""
import bisect
import json
import math
import random
import time
import urllib.request

from . import store

MODE = {"demo": False, "range": "2y", "no_news": False}  # backtest: range "5y", no_news True
UA = {"User-Agent": "Mozilla/5.0 (StockAI research bot)"}
_mem = {}


def _fetch_yahoo(ticker, rng="2y"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range={rng}&interval=1d"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        js = json.loads(r.read().decode("utf-8"))
    res = js["chart"]["result"][0]
    ts = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0].get("close") or []
    return [(t, round(c, 4)) for t, c in zip(ts, closes) if c is not None]


def _synthetic(ticker, days=900):
    """Deterministic random walk per ticker with a hidden drift and regime changes, so the learning loop has
    something real to find (momentum persists a while, then flips)."""
    rnd = random.Random(sum(ord(c) * (i + 1) for i, c in enumerate(ticker)))
    end = int(time.time() // 86400) * 86400
    price = rnd.uniform(30, 400)
    vol = rnd.uniform(0.012, 0.03)
    drift = rnd.uniform(-0.0006, 0.0012)
    out = []
    for i in range(days):
        if i % 120 == 0:
            drift = drift * 0.3 + rnd.uniform(-0.0008, 0.0014)
        price *= math.exp(drift + rnd.gauss(0, vol))
        t = end - (days - 1 - i) * 86400
        if time.gmtime(t).tm_wday < 5:
            out.append((t, round(price, 4)))
    return out


def history(ticker):
    key = ("demo" if MODE["demo"] else "live", MODE["range"], ticker)
    fname = f"prices/{ticker}.json" if MODE["range"] == "2y" else f"prices/{ticker}-{MODE['range']}.json"
    cached = _mem.get(key)
    if not cached or (not MODE["demo"] and time.time() - cached[0] > 6 * 3600):
        series = None
        if MODE["demo"]:
            series = _synthetic(ticker)
        else:
            disk = store.load(fname)
            if disk and time.time() - disk.get("at", 0) < 6 * 3600:
                series = [tuple(x) for x in disk["series"]]
            else:
                try:
                    series = _fetch_yahoo(ticker, MODE["range"])
                    store.save(fname, {"at": time.time(), "series": series})
                except Exception as e:  # network down: fall back to the last copy on disk
                    store.journal("alert", "news-scout", f"price fetch failed for {ticker}: {e}")
                    series = [tuple(x) for x in (disk or {}).get("series", [])]
        series = series or []
        cached = (time.time(), series, [p[0] for p in series])
        _mem[key] = cached
    n = bisect.bisect_right(cached[2], store.now())   # never later than the clock: no peeking ahead
    return cached[1][:n]


def last_price(ticker):
    h = history(ticker)
    return (h[-1][1], h[-1][0]) if h else (None, None)


def price_on(ticker, t):
    """Close on or before time t (used by the reviewer to judge old predictions)."""
    h = history(ticker)
    i = bisect.bisect_right([p[0] for p in h], t)
    return h[i - 1][1] if i else None
