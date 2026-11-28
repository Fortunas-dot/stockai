# Backtest results

`python -m stockai backtest --years 4`, run 28 Nov 2026. Real Yahoo daily prices, 24 stocks, 29 Nov 2022 – 23 Nov 2026,
a cycle every 5 days, fee + slippage included. No news (old headlines are not freely available).

| | Total | Per year | Max drawdown | Volatility | Sharpe |
|---|---|---|---|---|---|
| Team, learning brain | +21.8% | +5.1% | −17.1% | 14.2% | 0.42 |
| Team, frozen weights | +23.7% | +5.5% | −19.6% | 14.7% | 0.43 |
| Buy & hold, equal weight | +22.8% | +5.3% | −22.1% | 17.2% | 0.38 |

Per year (learning / frozen / buy & hold): 2022 −2.5 / −2.5 / −6.4 · 2023 +12.7 / +16.0 / +20.9 ·
2024 +12.0 / +14.7 / +9.4 · 2025 +9.9 / +4.6 / +9.2 · 2026 −10.0 / −9.0 / −9.1 (%).

## What it means
- **No return edge.** The team earns about what buy-and-hold earns. The hit rate is 52%, close to a coin toss.
- **Less risk.** Drawdown −17% vs −22% and lower volatility: the cash buffer, caps and stop loss do their job.
- **The learning does not help yet.** Measured skill per signal is tiny (IC between −0.03 and +0.05), so the brain
  mostly chases noise: 138 versions in 4 years, ending with 38% on 1-month momentum.
- Hindsight bias: the universe is today's list of sustainable companies.

## Next
- Learn only from skill that is statistically clear (|IC| above noise for the sample size), and more slowly.
- Fewer trades (581 in 4 years).
- The untested part, news read by Claude, can only be judged by running on paper going forward.
