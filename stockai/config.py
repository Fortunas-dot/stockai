"""All team numbers live here (same idea as DEFAULT_SETTINGS in Fortuna HQ). No settings screen: change them in code.

Rules the risk manager enforces come from here and from shared/MANDATE.md. When you change a number, also update
MANDATE.md and the playbook changelog so the team's brain stays in sync.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_SETTINGS = {
    # --- mode ---------------------------------------------------------------------------------------------
    "broker": "paper",              # "paper" (local, fake money) or "alpaca" (paper or live account, see broker.py)
    "live_trading": False,          # True only with a live broker account. Then EVERY order waits for the owner.
    "autopilot": True,              # paper mode: run cycles on a timer and execute approved orders by itself
    "cycle_hours": 6,               # how often the orchestrator runs a full cycle when autopilot is on
    "review_hours": 24,             # how often the reviewer scores old predictions and retrains the brain
    "starting_cash": 100.0,         # paper account start: the owner's 100 euro test (one currency, no FX)
    "fee_fixed": 1.0,               # paper broker: fixed cost per trade. Set it to your broker's real fee (0 if commission-free)
    # --- portfolio manager ---------------------------------------------------------------------------------
    "max_holdings": 12,
    "min_score": 0.10,              # a stock needs at least this score (-1..1) to be bought
    "sell_score": -0.10,            # a holding below this score is sold
    "cash_buffer": 0.05,            # always keep 5% cash
    "rebalance_days": 21,           # rebuild the portfolio every 21 trading days; in between only the stop loss trades (keeps costs low)
    "rebalance_band": 0.02,         # ignore weight drifts smaller than 2% of equity (no churn)
    "min_order": 2.0,               # no orders smaller than this (a 100 euro account has positions of ~8 euro)
    # --- risk manager (veto) -------------------------------------------------------------------------------
    "max_position": 0.10,           # max 10% of equity in one stock
    "max_sector": 0.30,             # max 30% of equity in one sector
    "stop_loss": -0.15,             # sell a position that is 15% below its average cost
    "max_orders_per_cycle": 8,
    "daily_loss_halt": -0.04,       # equity down 4% since yesterday: no new buys this cycle
    "max_data_age_days": 5,         # price older than this (market days ignored): no trade in that stock
    "controversy_block": 0.6,       # ESG controversy level (0..1) at or above this: no buying
    # --- learning -------------------------------------------------------------------------------------------
    "horizon_days": 20,             # a prediction is judged after 20 calendar days
    "learning_rate": 0.25,
    "min_weight": 0.02,
    "max_weight": 0.40,             # no single signal may drive more than 40% of the score (robustness)
    "min_samples": 30,              # judged predictions needed before the brain analyses anything
    "min_periods": 12,              # independent (non-overlapping) periods needed before any weight may move
    # --- AI (optional, Claude) ------------------------------------------------------------------------------
    "ai_model": "claude-opus-5-5",
    "ai_effort": "low",
    "ai_news": True,                # use Claude to read headlines when ANTHROPIC credentials exist
    "ai_weekly_reflection": True,   # reviewer asks Claude for lessons + playbook proposals once a week
    # --- knowledge base (online sources) -------------------------------------------------------------------
    "knowledge_auto_learn": False,  # let Claude learn new relevant items by itself (costs a few cents each)
    "knowledge_weekly_cap": 5,      # max items auto-learned per week
}

# starting weights of the signals the quant + ESG + news agents produce; the reviewer retrains these
DEFAULT_WEIGHTS = {
    "momentum_3m": 0.22,
    "momentum_1m": 0.10,
    "trend": 0.18,
    "low_volatility": 0.12,
    "drawdown": 0.08,
    "news_sentiment": 0.15,
    "esg": 0.15,
}


def data_dir():
    d = Path(os.environ.get("STOCKAI_DIR") or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or (ROOT / "data"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def settings():
    return dict(DEFAULT_SETTINGS)
