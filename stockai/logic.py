"""The team's whole logic as data, for Brain › Logic. Built from the code's own numbers (config.py, with the comment
next to each number), the brain's current weights, and the rule files, so the page can never drift from what runs.
"""
import re

from . import brain, config

STEPS = [
    {"agent": "news-scout", "name": "Read the news",
     "what": "Yahoo Finance + Google News RSS per stock. Each new headline gets a tone (-1..1) and an ESG controversy "
             "level (0..1): Claude reads them when a key is set, otherwise word lists do.",
     "formula": "news tone = recency-weighted mean of headline tones, last 7 days (half-life 3 days); "
                "controversy = worst headline of the last 14 days, fading with a 10-day half-life"},
    {"agent": "quant-analyst", "name": "Compute signals",
     "what": "From daily closes: 3-month and 1-month momentum, price vs 150-day average, 60-day volatility "
             "(lower is better), distance from the 1-year peak.",
     "formula": "each signal is compared with the other stocks: z-score, clipped at ±2.5, divided by 2.5 -> -1..1"},
    {"agent": "esg-analyst", "name": "ESG screen",
     "what": "Only the sustainable universe; excluded activities never enter. The ESG rating drops with news controversies.",
     "formula": "esg = base rating - 0.6 × controversy; at controversy >= controversy_block no buying"},
    {"agent": "quant-analyst", "name": "Score",
     "what": "One score per stock from all signals, with the brain's current weights. Every score is written to the "
             "prediction ledger so it can be judged later.",
     "formula": "score = Σ weight × signal / Σ weights  (-1..1)"},
    {"agent": "portfolio-manager", "name": "Target portfolio",
     "what": "Only every rebalance_days trading days (stop loss on any day). Stop loss first. Holdings stay while score >= sell_score; new names need min_score. Best max_holdings "
             "stocks, weights by score, capped per stock and sector, cash buffer kept.",
     "formula": "weight ∝ max(score, 0) + 0.05, × (1 - cash_buffer), capped at max_position and max_sector; "
                "orders only when the gap > max(rebalance_band × equity, min_order)"},
    {"agent": "risk-manager", "name": "Risk check (veto)",
     "what": "Every order is re-checked; buys may be trimmed or blocked, sells always pass.",
     "formula": "blocks: daily drop <= daily_loss_halt, price older than max_data_age_days, controversy >= "
                "controversy_block, > max_orders_per_cycle; trims to position, sector and cash room"},
    {"agent": "trader", "name": "Execute",
     "what": "Paper account + autopilot: executes. Live money or autopilot off: waits for the owner's Approve. "
             "Live keys while live_trading is off: refuses everything.",
     "formula": "market orders by amount; paper fills at last close ± 0.05% slippage + fee_fixed per trade"},
    {"agent": "reviewer", "name": "Judge and learn",
     "what": "After horizon_days each prediction is judged against the universe. Per signal, sector and stock the "
             "skill is measured; beliefs are written from it.",
     "formula": "excess = stock return - universe average. Evidence is counted per independent period (prediction "
                "moments at least horizon_days apart, so no price move counts twice): per period IC = correlation"
                "(signal, excess) across the stocks; skill = mean IC; t = mean / (sd / √(k-1)) over k periods"},
    {"agent": "reviewer", "name": "Improve (tested)",
     "what": "No weight moves before min_periods independent periods (about 8 months). The starting weights are the "
             "prior: a signal with t >= 2 on the older 70% of periods gains weight, t <= -2 loses weight, anything "
             "else drifts back to its starting weight. The candidate is tested on the newest 30% of periods it was not "
             "learned from and adopted only if better; otherwise rejected and written down. Follow-up after 6 new periods.",
     "formula": "target = start weight × (1 + t/4) if t >= 2, × (1 + t/4) if t <= -2, else start weight; "
                "new = (1 - learning_rate) × old + learning_rate × target; floor min_weight, cap max_weight; "
                "adopt if test IC(new) >= test IC(old) + 0.005 over >= 4 periods"},
    {"agent": "reviewer", "name": "Reflect",
     "what": "Post-mortem on every closed position (thesis right / wrong / flat vs the universe), a daily reflection "
             "(went well, went wrong, next) and a weekly one (with Claude: lessons + proposals for the owner).",
     "formula": "thesis right if excess > +1%, wrong if < -1% over the holding period"},
]


def settings_explained():
    txt = (config.ROOT / "stockai" / "config.py").read_text(encoding="utf-8")
    notes = {}
    section = ""
    for line in txt.splitlines():
        m = re.match(r'\s*# --- (.+?) -', line)
        if m:
            section = m.group(1)
        m = re.match(r'\s*"(\w+)":\s*([^#]+?),?\s*(?:#\s*(.*))?$', line)
        if m and m.group(1) in config.DEFAULT_SETTINGS:
            notes[m.group(1)] = {"section": section, "note": (m.group(3) or "").strip()}
    return [{"key": k, "value": v, **notes.get(k, {"section": "", "note": ""})} for k, v in config.settings().items()]


def files():
    out = {}
    for name, p in [("Mandate", config.ROOT / "shared" / "MANDATE.md"),
                    ("Playbook", config.ROOT / "shared" / "learning" / "playbook.md")]:
        out[name] = p.read_text(encoding="utf-8") if p.exists() else ""
    return out


def souls():
    out = {}
    d = config.ROOT / "agents"
    if d.exists():
        for p in sorted(d.glob("*/SOUL.md")):
            out[p.parent.name] = p.read_text(encoding="utf-8")
    return out


def build():
    b = brain.load()
    return {"steps": STEPS, "settings": settings_explained(), "weights": b["weights"], "labels": brain.LABEL,
            "files": files(), "souls": souls()}
