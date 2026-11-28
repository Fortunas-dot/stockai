"""News scout: reads free RSS feeds per stock (Yahoo Finance + Google News), scores each headline, keeps 14 days.

Scoring: Claude reads the headlines when a key is set (ai.py, one call per cycle for all stocks), otherwise a word
list does it. Every headline also gets an ESG controversy level from universe.CONTROVERSY_WORDS.
"""
import email.utils
import hashlib
import random
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import ai, market, store, universe

POS = ["beat", "beats", "record", "surge", "soar", "jump", "rally", "upgrade", "upgraded", "outperform", "raises",
       "raised", "growth", "strong", "profit", "wins", "win", "contract", "award", "breakthrough", "expands",
       "approval", "approved", "buyback", "dividend", "partnership", "tops", "bullish", "all-time high", "gain"]
NEG = ["miss", "misses", "plunge", "fall", "falls", "drop", "drops", "slump", "downgrade", "downgraded", "cut",
       "cuts", "fell", "slides", "slid", "lower", "sell-off", "weak", "loss", "losses", "warning", "warns", "probe", "lawsuit", "recall", "delay", "bearish",
       "underperform", "tumble", "sinks", "slashes", "layoffs", "halt", "fraud", "decline", "lower guidance"]


def lexicon_score(text):
    t = " " + re.sub(r"[^a-z0-9\- ]", " ", (text or "").lower()) + " "
    p = sum(t.count(f" {w} ") for w in POS)
    n = sum(t.count(f" {w} ") for w in NEG)
    return 0.0 if p + n == 0 else max(-1.0, min(1.0, (p - n) / (p + n)))


def controversy(text):
    t = (text or "").lower()
    return max([v for w, v in universe.CONTROVERSY_WORDS.items() if w in t] or [0.0])


def _rss(url):
    req = urllib.request.Request(url, headers=market.UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        try:
            t = email.utils.parsedate_to_datetime(pub).timestamp() if pub else time.time()
        except (TypeError, ValueError):
            t = time.time()
        if title:
            out.append({"title": title, "link": link, "t": t})
    return out


def _fetch_live(ticker, name):
    items = []
    feeds = [
        f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US",
        "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": f'"{name}" stock when:7d', "hl": "en-US", "gl": "US", "ceid": "US:en"}),
    ]
    for f in feeds:
        time.sleep(0.4)   # be polite: Yahoo answers 429 when asked too fast
        try:
            items += _rss(f)
        except Exception as e:
            store.journal("alert", "news-scout", f"news feed failed for {ticker}: {e}")
    return items


DEMO_POS = ["{n} beats estimates, raises guidance", "{n} wins large contract", "Analysts upgrade {n} to outperform",
            "{n} expands capacity as demand surges", "{n} announces buyback"]
DEMO_NEG = ["{n} misses estimates, shares fall", "{n} warns on weak demand", "Analysts downgrade {n}",
            "{n} faces lawsuit over product recall", "{n} delays project, cuts outlook"]
DEMO_ESG = ["{n} accused of greenwashing in report", "Regulators open investigation into {n} pollution"]


def _fetch_demo(ticker, name):
    """Synthetic headlines whose tone weakly leads the synthetic price (so the news signal is learnable)."""
    full = market._synthetic(ticker)
    now = store.now()
    idx = max(i for i, p in enumerate(full) if p[0] <= now) if full and full[0][0] <= now else None
    if idx is None:
        return []
    fwd = full[min(idx + 10, len(full) - 1)][1] / full[idx][1] - 1
    rnd = random.Random(f"{ticker}{store.day()}")
    out = []
    for k in range(rnd.randint(1, 3)):
        good = (fwd + rnd.gauss(0, 0.12)) > 0
        tpl = rnd.choice(DEMO_POS if good else DEMO_NEG)
        if rnd.random() < 0.04:
            tpl = rnd.choice(DEMO_ESG)
        out.append({"title": tpl.format(n=name), "link": "", "t": now - k * 3600 * 7})
    return out


def scan(tickers):
    """Fetch, dedupe, score and store headlines for these tickers. Returns {ticker: [items in last 14 days]}."""
    if market.MODE["no_news"]:   # backtest on real prices: old headlines are not freely available
        return {}
    db = store.load("news.json", {}) or {}
    now = store.now()
    fresh = {}
    for tk, meta in tickers.items():
        items = _fetch_demo(tk, meta[0]) if market.MODE["demo"] else _fetch_live(tk, meta[0])
        known = {x["id"] for x in db.get(tk, [])}
        for it in items:
            it["id"] = hashlib.sha1((it["title"].lower()[:90]).encode()).hexdigest()[:12]
            if it["id"] in known or it["t"] > now:
                continue
            known.add(it["id"])
            it["sentiment"] = lexicon_score(it["title"])
            it["controversy"] = controversy(it["title"])
            it["by"] = "lexicon"
            fresh.setdefault(tk, []).append(it)
    # Claude re-reads only the new headlines, all stocks in one call
    if fresh and ai.available() and not market.MODE["demo"]:
        judged = ai.judge_headlines({tk: [x["title"] for x in v[:12]] for tk, v in fresh.items()})
        for tk, rows in (judged or {}).items():
            for it, j in zip(fresh.get(tk, []), rows):
                it.update({"sentiment": j["sentiment"], "controversy": j["controversy"], "why": j.get("why", ""),
                           "by": "claude"})
    for tk, v in fresh.items():
        db[tk] = (db.get(tk, []) + v)
    for tk in list(db):
        db[tk] = [x for x in db[tk] if now - x["t"] < 14 * 86400][-60:]
    store.save("news.json", db)
    n = sum(len(v) for v in fresh.values())
    store.journal("scan", "news-scout", f"read {n} new headlines for {len(tickers)} stocks")
    return db


def features(items, now=None):
    """News sentiment (recency weighted, last 7 days) and the worst controversy (last 14 days)."""
    now = now or store.now()
    num = den = 0.0
    worst = 0.0
    for it in items:
        age = (now - it["t"]) / 86400
        if age < 0:
            continue
        if age <= 7:
            w = 0.5 ** (age / 3)
            num += w * it["sentiment"]
            den += w
        worst = max(worst, it.get("controversy", 0) * (0.5 ** (age / 10)))
    return (num / den if den else 0.0), worst
