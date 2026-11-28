"""Optional Claude brain. Everything works without it (word lists + maths); with a key the news scout reads headlines
like an analyst and the reviewer writes weekly lessons and playbook proposals.

Key: set ANTHROPIC_API_KEY in the environment or in <data>/keys.env (never in chat, never in git).
Cost: one call per cycle for news (only new headlines) + one reflection a week, at low effort.
"""
import json
import os

from . import config, store

_client = {"c": None, "tried": False}


def _load_keys():
    p = config.data_dir() / "keys.env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def client():
    if not _client["tried"]:
        _client["tried"] = True
        _load_keys()
        if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            try:
                import anthropic
                _client["c"] = anthropic.Anthropic()
            except Exception as e:
                store.journal("alert", "orchestrator", f"Claude client not available: {e}")
    return _client["c"]


def available():
    return config.settings()["ai_news"] and client() is not None


def _ask_json(system, prompt, schema, max_tokens=8000):
    c = client()
    if c is None:
        return None
    s = config.settings()
    try:
        import anthropic
        resp = c.beta.messages.create(
            model=s["ai_model"],
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": s["ai_effort"], "format": {"type": "json_schema", "schema": schema}},
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        if resp.stop_reason in ("refusal", "max_tokens"):
            store.journal("alert", "orchestrator", f"Claude stopped: {resp.stop_reason}")
            return None
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return json.loads(text)
    except anthropic.RateLimitError:
        store.journal("alert", "orchestrator", "Claude rate limit: kept the word-list scores this time")
    except anthropic.APIStatusError as e:
        store.journal("alert", "orchestrator", f"Claude API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        store.journal("alert", "orchestrator", "Claude not reachable: kept the word-list scores this time")
    except ValueError as e:
        store.journal("alert", "orchestrator", f"Claude answer was not valid JSON: {e}")
    return None


NEWS_SYSTEM = """You are the news scout of a sustainable equity portfolio team. For each headline judge:
- sentiment: expected effect on the stock price over the next weeks, -1 (very negative) to 1 (very positive), 0 if noise.
- controversy: ESG controversy level 0 (none) to 1 (severe: fraud, forced labour, major pollution, greenwashing proven).
- why: max 15 words.
Judge only from the headline. Return the items in the same order as given."""

NEWS_SCHEMA = {
    "type": "object",
    "properties": {"stocks": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "ticker": {"type": "string"},
            "items": {"type": "array", "items": {
                "type": "object",
                "properties": {"sentiment": {"type": "number"}, "controversy": {"type": "number"},
                               "why": {"type": "string"}},
                "required": ["sentiment", "controversy", "why"], "additionalProperties": False}},
        },
        "required": ["ticker", "items"], "additionalProperties": False}}},
    "required": ["stocks"], "additionalProperties": False,
}


def judge_headlines(by_ticker):
    """{ticker: [headline, ...]} -> {ticker: [{sentiment, controversy, why}, ...]} or None."""
    prompt = "\n\n".join(f"{tk}:\n" + "\n".join(f"{i + 1}. {h}" for i, h in enumerate(hs)) for tk, hs in by_ticker.items())
    js = _ask_json(NEWS_SYSTEM, prompt, NEWS_SCHEMA)
    if not js:
        return None
    clamp = lambda x, a, b: max(a, min(b, float(x)))
    out = {}
    for s in js.get("stocks", []):
        out[s["ticker"]] = [{"sentiment": clamp(i["sentiment"], -1, 1), "controversy": clamp(i["controversy"], 0, 1),
                             "why": i.get("why", "")} for i in s.get("items", [])]
    return out


REFLECT_SYSTEM = """You are the reviewer of a sustainable equity portfolio team (paper or live, always long only).
You get last week's journal, the current signal weights, the measured skill of each signal and the portfolio result.
Write short, concrete lessons the team should keep, and at most 3 proposals to change a setting or rule.
Proposals are only hypotheses: the owner decides. Never propose leverage, shorting, options or dropping the ESG screen."""

REFLECT_SCHEMA = {
    "type": "object",
    "properties": {
        "lessons": {"type": "array", "items": {"type": "string"}},
        "proposals": {"type": "array", "items": {
            "type": "object",
            "properties": {"setting": {"type": "string"}, "to": {"type": "string"}, "why": {"type": "string"}},
            "required": ["setting", "to", "why"], "additionalProperties": False}},
    },
    "required": ["lessons", "proposals"], "additionalProperties": False,
}


def reflect(context):
    return _ask_json(REFLECT_SYSTEM, json.dumps(context, default=str)[:60000], REFLECT_SCHEMA)
