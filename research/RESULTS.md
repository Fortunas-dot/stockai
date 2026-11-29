# Results of the pre-registered hypotheses

Run 29 Nov 2026 with `python -m stockai research` (raw numbers: `research/results.json`). Rules: `HYPOTHESES.md`,
committed before the run (commit 6270965). Period 8 Dec 2017 – 27 Nov 2026 (2,253 trading days); half 1 ends
around May 2022 (includes the 2020 crash), half 2 after it (includes the 2022 bear market). 0.10% cost per euro traded.

| Strategy | CAGR | Sharpe | Max DD | Sharpe half 1 | Sharpe half 2 | Turnover/yr |
|---|---|---|---|---|---|---|
| Baseline: equal weight, monthly | +17.2% | 0.88 | −33.8% | 1.17 | 0.52 | 0.3 |
| H1 trend filter per stock | +8.8% | 0.66 | −28.6% | 0.99 | 0.19 | 4.3 |
| H2 market filter | +10.2% | 0.65 | −30.5% | 0.93 | 0.31 | 3.2 |
| H4 low volatility | +15.2% | 0.83 | −33.6% | 1.07 | 0.52 | 0.4 |
| H5 12-1 momentum, top 8 | +20.0% | 0.80 | −39.3% | 1.22 | 0.27 | 5.0 |
| H6 1-month reversal, worst 8 | +13.7% | 0.62 | −39.2% | 0.98 | 0.23 | 16.6 |
| Team score, every 5 days | +17.5% | 0.83 | −38.7% | 0.98 | 0.66 | 13.0 |
| Team score, every 21 days | +19.2% | 0.87 | −39.7% | 1.03 | 0.69 | 6.0 |

## Verdicts

| # | Hypothesis | Verdict | Why |
|---|---|---|---|
| H1 | Trend filter per stock cuts drawdown cheaply | **Fail** | Drawdown only 16% / 37% smaller (rule: 25% in both halves) and it cost 8.4 points of CAGR a year: it sold in the 2020 crash and missed the rebound. |
| H2 | Market filter cuts drawdown cheaply | **Fail** | Drawdown 10% / 24% smaller, CAGR 7.1 points a year lower. Same story. |
| H3 | A fixed 15% stop loss hurts | **Fail (not proven)** | The stop lowered Sharpe in 50% of stocks in half 1 and 62% in half 2: neutral, not clearly harmful. |
| H4 | Low volatility beats equal weight | **Fail** | Sharpe slightly lower in both halves (−0.10 / −0.00). |
| H5 | 12-1 momentum beats equal weight | **Fail** | Better in half 1 (+0.05), much worse in half 2 (−0.25), higher drawdown. Higher CAGR on the full period came with more risk. |
| H6 | 1-month reversal beats equal weight | **Fail** | Worse in both halves, and 16× turnover a year. |
| H7 | The team's score works better when trading every 21 days than every 5 | **Pass** | Sharpe +0.045 and +0.033 higher with half the turnover. Small, but consistent and in line with the earlier backtests. |
| H8 | The team's score has no consistent edge | **Pass (confirmed)** | Worse than equal weight in half 1 (−0.14), better in half 2 (+0.17): no consistent edge. Higher drawdown (−39.7% vs −33.8%). |

## What it means
- **Nothing beat simply holding all 24 stocks in equal weight and rebalancing once a month.** Not the classic
  factors (momentum, low volatility, reversal), not the drawdown protection (trend and market filters), not the
  team's own score. With 24 stocks and 9 years, these effects are either gone, too small, or drowned in noise.
- **The drawdown protection rules are expensive.** They avoid part of a crash but miss the recovery. Over 9 years
  that cost 7–8 points of return a year: much more than they saved.
- **The one useful finding (H7): trade less.** Same decisions, half the trading, slightly better on risk-adjusted
  return in both halves.
- **Caveat:** these are 24 stocks picked with today's knowledge (survivors). Absolute returns (+17% a year) are
  flattered by that; the comparisons between strategies are less affected, because all of them use the same stocks.
