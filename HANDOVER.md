# Fortuna Capital: handover

A sustainable stock portfolio run by an AI team, built 28 Nov 2026. Python standard library (+ optional `anthropic`).

## Start
```
python -m stockai simulate --days 400   # offline replay on synthetic data, own folder data-sim/ (about 1 minute)
python -m stockai serve --demo          # dashboard with synthetic prices/news, folder data-demo/  -> http://127.0.0.1:8790
python -m stockai serve                 # real prices (Yahoo) + real news (RSS), paper account in data/
python -m stockai backtest --years 4    # real prices: learning vs frozen weights vs buy-and-hold
python -m stockai cycle | review | status
```

## The team (agents/<name>/SOUL.md)
| Agent | Name | Code | Does |
|---|---|---|---|
| orchestrator | Atlas | `orchestrator.py` | runs the cycle, decides auto vs owner approval |
| news-scout | Iris | `news.py` (+ `ai.py`) | Yahoo/Google News RSS, tone + ESG controversy per headline |
| esg-analyst | Verde | `universe.py`, `signals.py` | sustainable universe, exclusions, controversy penalty |
| quant-analyst | Vector | `signals.py` | momentum, trend, volatility, drawdown, cross-sectional |
| portfolio-manager | Aurelia | `portfolio.propose` | target portfolio + orders |
| risk-manager | Sentinel | `portfolio.check` | veto: position/sector/cash/stop loss/ESG/data age |
| trader | Swift | `broker.py` | PaperBroker (local) or AlpacaBroker (paper/live) |
| reviewer | Sage | `brain.py`, `orchestrator.review` | judges predictions, retrains weights, versions, lessons |

## Data (per workspace folder, `STOCKAI_DIR`, default `data/`)
`portfolio.json` (paper account, trades, equity curve), `brain.json` + `brain_versions/`, `predictions.json`
(ledger), `news.json`, `journal.json` (team log), `inbox.json` (orders waiting for the owner), `proposals.json`,
`last_cycle.json`, `prices/`, `keys.env` (secrets, git-ignored).

## Keys (optional)
- `ANTHROPIC_API_KEY`: Claude reads headlines (one call per cycle) + weekly reflection. Model in `config.py`.
- `ALPACA_KEY_ID`, `ALPACA_SECRET_KEY`, `ALPACA_BASE_URL` (default paper). Set `broker = "alpaca"` in config.

## Railway (dashboard on a web address)
`railway.json` starts `python -m stockai serve`; it listens on Railway's `PORT`. In the Railway service:
1. **Variables:** `STOCKAI_PASSWORD` (required: without it the server refuses to start on a public address).
   Optional: `ANTHROPIC_API_KEY`, Alpaca keys.
2. **Volume** mounted at `/data`: the portfolio, brain and journal live there. Without it every deploy starts empty
   (the dashboard shows a red bar).
3. **Networking:** Generate Domain. Sign in with the password (cookie 30 days; a new password signs everyone out).

## Going live (owner only, later)
1. Months of paper results that beat the benchmark after costs.
2. Alpaca live account, keys in `data/keys.env`, `ALPACA_BASE_URL=https://api.alpaca.markets`.
3. `broker = "alpaca"`, `live_trading = True` in `config.py`. Every order then waits in Overview › Needs your yes.

## Status
- Verified: offline simulation (400 days, brain retrained to v17, risk vetoes, stop losses, trades).
- Not yet verified: Claude news reading (no key on the laptop), Alpaca (no account).
- Simulator news leads prices on purpose: its returns prove the mechanics, not an edge.
