"""Knowledge base: online sources the team learns from (same idea as the e-com Knowledge base).

A source is any public feed: a YouTube channel (link, @handle or channel id), a blog or a newsletter with RSS/Atom.
Feeds are read for free twice a day. Every new item is tagged with the parts of our method it talks about
(momentum, volatility, ESG ...), so the owner sees at once what is relevant.

"Learn" turns one item into lessons: Claude reads the title and the description/article text and writes what our
team should take from it. Lessons that suggest a change to the method become improvement moments with status
"proposed": nothing changes until a test or the owner says so. Learning costs a few cents, so it only runs on a
click, or with auto-learn switched on (off by default) within a weekly cap.
Stored in <data>/knowledge.json and written as a readable file <data>/learning/knowledge.md.
"""
import email.utils
import html
import re
import threading
import time
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET

from . import ai, config, improve, store

FILE = "knowledge.json"
UA = {"User-Agent": "Mozilla/5.0 (fortuna-capital)", "Accept-Language": "en"}
_lock = threading.Lock()

SEED = [
    {"name": "Alpha Architect", "url": "https://alphaarchitect.com/feed/",
     "focus": "Evidence-based factor research: momentum, value, low volatility, trend following"},
    {"name": "Aswath Damodaran", "url": "https://aswathdamodaran.blogspot.com/feeds/posts/default",
     "focus": "Valuation, risk, ESG critique, market regimes"},
    {"name": "Ben Felix", "url": "https://www.youtube.com/@BenFelixCSI",
     "focus": "Evidence-based investing, factor premiums, diversification"},
]

TOPICS = {   # tag -> words; tags map to our signals and rules so relevance is visible at a glance
    "momentum_3m": ["momentum", "trend following", "time-series momentum", "cross-sectional momentum"],
    "momentum_1m": ["short-term reversal", "1-month", "reversal"],
    "trend": ["moving average", "trend"],
    "low_volatility": ["low volatility", "low-volatility", "volatility", "defensive", "betting against beta"],
    "drawdown": ["drawdown", "52-week high", "peak"],
    "news_sentiment": ["sentiment", "news", "earnings surprise", "analyst"],
    "esg": ["esg", "sustainab", "climate", "green", "carbon", "impact investing"],
    "risk": ["risk", "position size", "diversification", "concentration", "stop loss", "rebalanc"],
    "costs": ["turnover", "transaction cost", "fees", "trading cost"],
}


def _get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _youtube_feed(text):
    t = text.strip()
    m = re.search(r"(UC[\w-]{22})", t)
    if not m:
        page_url = t if t.startswith("http") else f"https://www.youtube.com/@{t.lstrip('@')}"
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', _get(page_url))
        if not m:
            raise RuntimeError("could not find the YouTube channel id")
    return f"https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}"


def feed_url(text):
    t = (text or "").strip()
    if "youtube.com" in t or t.startswith("@") or re.fullmatch(r"UC[\w-]{22}", t):
        return _youtube_feed(t), "youtube"
    if not re.match(r"https?://", t):
        raise RuntimeError("give a feed link, a blog link or a YouTube channel")
    return t, "rss"


def _clean(s, n=1500):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def parse(xml):
    root = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    items = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((c for c in it if c.tag.split("}")[-1] == name), None)
        title = (get("title").text if get("title") is not None else "") or ""
        link_el = get("link")
        link = (link_el.get("href") or link_el.text or "") if link_el is not None else ""
        desc = ""
        for name in ("description", "summary", "content", "encoded"):
            el = get(name)
            if el is not None and el.text:
                desc = el.text
                break
        if not desc:   # YouTube keeps the description in media:group/media:description
            for c in it.iter():
                if c.tag.endswith("description") and c.text:
                    desc = c.text
                    break
        pub = None
        for name in ("pubDate", "published", "updated"):
            el = get(name)
            if el is not None and el.text:
                pub = el.text
                break
        t = time.time()
        if pub:
            try:
                t = email.utils.parsedate_to_datetime(pub).timestamp()
            except (TypeError, ValueError):
                try:
                    t = time.mktime(time.strptime(pub[:19], "%Y-%m-%dT%H:%M:%S"))
                except ValueError:
                    pass
        if title.strip():
            items.append({"title": _clean(title, 200), "link": link.strip(), "t": t, "text": _clean(desc)})
    return items


def tags(text):
    t = (text or "").lower()
    return [k for k, words in TOPICS.items() if any(w in t for w in words)]


def load():
    db = store.load(FILE)
    if not db:
        db = {"sources": [dict(s, id="s_" + uuid.uuid4().hex[:6], feed=None, kind=None, added=time.time(),
                               last_check=0, error=None) for s in SEED], "items": [], "learned_week": {}}
        store.save(FILE, db)
    return db


def add_source(name, url, focus=""):
    with _lock:
        db = load()
        db["sources"].append({"id": "s_" + uuid.uuid4().hex[:6], "name": name or url, "url": url, "focus": focus,
                              "feed": None, "kind": None, "added": time.time(), "last_check": 0, "error": None})
        store.save(FILE, db)
    return check(force=True)


def remove_source(sid):
    with _lock:
        db = load()
        db["sources"] = [s for s in db["sources"] if s["id"] != sid]
        store.save(FILE, db)


def check(force=False):
    """Read every source's feed (free). Twice a day unless forced."""
    with _lock:
        db = load()
        known = {i["link"] or i["title"] for i in db["items"]}
        new = 0
        for s in db["sources"]:
            if not force and time.time() - s.get("last_check", 0) < 12 * 3600:
                continue
            try:
                if not s.get("feed"):
                    s["feed"], s["kind"] = feed_url(s["url"])
                for it in parse(_get(s["feed"]))[:15]:
                    key = it["link"] or it["title"]
                    if key in known:
                        continue
                    known.add(key)
                    it.update({"id": "k_" + uuid.uuid4().hex[:8], "source": s["id"], "source_name": s["name"],
                               "tags": tags(it["title"] + " " + it["text"]), "status": "new", "lessons": []})
                    db["items"].append(it)
                    new += 1
                s["error"] = None
            except Exception as e:
                s["error"] = str(e)[:200]
            s["last_check"] = time.time()
        db["items"] = sorted(db["items"], key=lambda x: -x["t"])[:400]
        store.save(FILE, db)
    if new:
        store.journal("scan", "reviewer", f"knowledge base: {new} new items from {len(db['sources'])} sources")
    return {"new": new}


LEARN_SYSTEM = """You help a sustainable, long-only equity portfolio team learn from experts.
The team ranks ~24 sustainable stocks with signals (3-month and 1-month momentum, trend vs 150-day average, low
volatility, distance from 1-year peak, news tone, ESG rating), holds max 12, max 10% per stock, 30% per sector,
5% cash, 15% stop loss, and retrains signal weights from its own judged predictions.
From the item below, write only lessons that apply to this team. For each: the lesson in one or two sentences, which
part of the method it touches (one of: momentum_3m, momentum_1m, trend, low_volatility, drawdown, news_sentiment,
esg, risk, costs, universe, general), and if it suggests a concrete testable change, that change (else empty).
Never suggest leverage, shorting, options or dropping the ESG screen. If nothing applies, return no lessons."""

LEARN_SCHEMA = {
    "type": "object",
    "properties": {"lessons": {"type": "array", "items": {
        "type": "object",
        "properties": {"lesson": {"type": "string"}, "touches": {"type": "string"}, "change": {"type": "string"}},
        "required": ["lesson", "touches", "change"], "additionalProperties": False}}},
    "required": ["lessons"], "additionalProperties": False,
}


def learn(item_id, auto=False):
    if not ai.client():
        return {"ok": False, "error": "Learning needs a Claude key (ANTHROPIC_API_KEY in data/keys.env)"}
    db = load()
    it = next((i for i in db["items"] if i["id"] == item_id), None)
    if not it:
        return {"ok": False, "error": "item not found"}
    js = ai._ask_json(LEARN_SYSTEM, f"Source: {it['source_name']}\nTitle: {it['title']}\nLink: {it['link']}\n\n{it['text']}",
                      LEARN_SCHEMA, max_tokens=4000)
    if js is None:
        return {"ok": False, "error": "Claude gave no answer (see Activity)"}
    lessons = []
    for l in js.get("lessons", [])[:6]:
        row = {"lesson": l["lesson"], "touches": l["touches"], "change": l["change"], "improvement": None}
        if l["change"].strip():
            imp = improve.add(l["change"], "knowledge", f"{l['lesson']} (from {it['source_name']}: {it['title']})",
                              "proposed", "reviewer", {"source": it["link"], "touches": l["touches"]})
            row["improvement"] = imp["id"]
        lessons.append(row)
    with _lock:
        db = load()
        for i in db["items"]:
            if i["id"] == item_id:
                i.update({"lessons": lessons, "status": "learned", "learned": time.time(), "auto": auto})
        wk = time.strftime("%Y-W%W")
        db["learned_week"][wk] = db["learned_week"].get(wk, 0) + 1
        store.save(FILE, db)
    for l in lessons:
        store.journal("lesson", "reviewer", f"From {it['source_name']}: {l['lesson']}")
    _write_md()
    return {"ok": True, "lessons": lessons}


def auto_learn():
    s = config.settings()
    if not s["knowledge_auto_learn"] or not ai.client():
        return 0
    db = load()
    wk = time.strftime("%Y-W%W")
    room = s["knowledge_weekly_cap"] - db["learned_week"].get(wk, 0)
    done = 0
    for it in [i for i in db["items"] if i["status"] == "new" and i["tags"]][:max(0, room)]:
        if learn(it["id"], auto=True).get("ok"):
            done += 1
    return done


def _write_md():
    db = load()
    lines = ["# What the team learned from online sources", ""]
    for it in db["items"]:
        if it.get("lessons"):
            lines.append(f"## {it['source_name']}: {it['title']}")
            lines.append(f"{it['link']}")
            lines += [f"- ({l['touches']}) {l['lesson']}" + (f" -> proposed: {l['change']}" if l["change"] else "")
                      for l in it["lessons"]]
            lines.append("")
    p = config.data_dir() / "learning" / "knowledge.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")


def mark(item_id, status):
    with _lock:
        db = load()
        for i in db["items"]:
            if i["id"] == item_id:
                i["status"] = status
        store.save(FILE, db)
