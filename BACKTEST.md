# Backtest results

`python -m stockai backtest --years 4`. Real Yahoo daily prices, 24 stocks, 29 Nov 2022 – 23 Nov 2026, a cycle every
5 days, fee + slippage included. No news (old headlines are not freely available), so news tone is 0 throughout.

## Latest run (28 Nov 2026, brain 1.2: evidence per independent period)

| | Total | Per year | Max drawdown | Volatility | Sharpe |
|---|---|---|---|---|---|
| Team, learning brain | +23.7% | +5.5% | −19.6% | 14.7% | 0.43 |
| Team, frozen weights | +23.7% | +5.5% | −19.6% | 14.7% | 0.43 |
| Buy & hold, equal weight | +22.8% | +5.3% | −22.1% | 17.2% | 0.38 |

Per year (team / buy & hold): 2022 −2.5 / −6.4 · 2023 +16.0 / +20.9 · 2024 +14.7 / +9.4 · 2025 +4.6 / +9.2 ·
2026 −9.0 / −9.1 (%).

The brain judged 4,944 predictions = **69 independent periods**. No signal came near clear evidence: every |t| < 1,
model IC +0.002 (t 0.06), hit rate 52%. So it never changed a weight and traded exactly like the frozen team.

## Earlier runs (same data, same period)

| Brain version | Learning team | What went wrong |
|---|---|---|
| 1.0 (moves weights on every review) | +21.8% | 138 versions: chased noise |
| 1.1 (t >= 2 + held-out test) | +7.7% | counted overlapping predictions as separate evidence, so noise looked significant: 36 adoptions |
| 1.2 (independent periods, prior = starting weights) | +23.7% | nothing: correctly saw no evidence and stayed put |

## What it means
- **No return edge from price signals.** The team earns about buy-and-hold (+0.9% over 4 years, within noise).
- **Less risk.** Lower drawdown and volatility than buy-and-hold: caps, cash buffer and stop loss work.
- **The learning now behaves.** It does not invent skill that is not there. In the simulator, where news does
  predict prices, it does learn (news weight 15% → 23% over ~a year, every step tested on unseen periods).
- **The open question is news.** Only paper trading with Claude reading live headlines can show whether it adds
  anything. Hindsight bias remains: the universe is today's list.
