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

## Dashboard (same structure as Fortuna HQ, e-com)
Side menu: **Office** (trading floor: six desks around the brain, ported canvas from HQ), Overview, Inbox ·
**Departments**: Research desk (news, ESG), Analysis (ranking), Portfolio (holdings + buy thesis, target, trades),
Risk (veto per order, limits), Trading desk (orders waiting for you) · **Brain**: Team brain (beliefs, skill per
signal / sector / stock, lessons), Logic (every step + formula, every number with its comment from `config.py`,
mandate, playbook, agent roles), Brain versions (what changed, why, the test it passed, follow-up), Improvements,
Reflections (post-mortems, daily, weekly, buy reasons), Knowledge base, Backtest · **Operate**: Agents, Agent work
(run log, step per agent), Activity (journal with filters).
Static files: `stockai/static/` (`hq.css`, `brain3d.js`, `office3d.js` ported from E-com Agents; `app.js`, `app.css`).

## Self-improvement (how the team gets better)
- `brain.py`: judges predictions, analyses skill per signal (IC, t-value, recent, rising vs falling markets), per
  sector and per stock, and writes **beliefs** with evidence. Only signals with t >= 2 gain weight; new weights are
  **tested on held-out predictions** and adopted only when better. Adopted or rejected = an **improvement moment**
  (`improve.py`); the same rejected change is not retried until `min_samples` new predictions exist. Adopted changes
  get a **follow-up** on later predictions (held / did not hold). Every adoption = a brain version with its reason.
- `reflect.py`: **post-mortem** per closed position (buy thesis vs result vs universe), **daily** reflection
  (went well / wrong / next), **weekly** reflection (Claude: lessons + up to 3 proposals for the owner).
- `knowledge.py`: **Knowledge base** of online sources (YouTube channels, blogs, RSS), read free twice a day,
  tagged by which signal/rule they touch. **Learn** (Claude, a few cents) turns an item into lessons; a lesson with a
  concrete change becomes a **proposed improvement** in the Inbox. Auto-learn off by default
  (`knowledge_auto_learn`, `knowledge_weekly_cap`). Seed sources: Alpha Architect, Aswath Damodaran, Ben Felix.
- `store.run_start/step/run_end`: run log (`runs.json`), shown in Agent work and as live agents in the office.

## Data (per workspace folder, `STOCKAI_DIR`, default `data/`)
`portfolio.json` (paper account, trades, equity curve), `brain.json` + `brain_versions/`, `predictions.json`
(ledger), `news.json`, `journal.json` (team log), `inbox.json` (orders waiting for the owner), `proposals.json`,
`last_cycle.json`, `prices/`, `improvements.json`, `reflections.json`, `knowledge.json`, `runs.json`,
`keys.env` (secrets, git-ignored).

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
- Not yet verified: anything with Claude (news reading, weekly reflection, Learn), Alpaca (no account).
- Simulator news leads prices on purpose: its returns prove the mechanics, not an edge.
