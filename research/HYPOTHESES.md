# Hypotheses (written and committed before any test ran)

Pre-registered on 29 Nov 2026, so the pass rules cannot be bent after seeing results.

## Data and method (the same for every test)
- Daily closes from Yahoo, 10 years (Nov 2016 – Nov 2026), the 24 stocks in `stockai/universe.py`.
  A stock joins once it has 260 days of history.
- Decisions use the close of day *t*; trades happen at the close of day *t+1* (no look-ahead).
- Cost: 0.10% of every euro traded (fees + slippage, conservative for a 10k account).
- **Baseline:** equal weight over all available stocks, rebalanced every 21 trading days.
- Tested over the full period and over two halves separately: H1 = first half (≈2017–2021, incl. the 2020 crash),
  H2 = second half (≈2022–2026, incl. the 2022 bear market and the lithium/solar collapse).
- Known bias that stays: the universe is today's list of companies (survivors, chosen with hindsight).
  It flatters every strategy equally, but absolute returns are too high.

## Multiple testing
Eight hypotheses on one dataset: by luck alone one could look good. That is why a hypothesis only passes when it
holds in **both halves** and on the full period. Anything else is "not proven", even when the full-period number
looks good.

## The hypotheses

| # | Hypothesis | Where it comes from | Pass rule |
|---|---|---|---|
| H1 | **Trend filter per stock**: hold a stock only while its price is above its 200-day average (else that slice is cash) gives a much smaller max drawdown than the baseline at little cost in return. | Our focus test: the only edge was getting out of Albemarle before it fell 70%. Faber (2007). | Max drawdown ≥ 25% smaller (relative) than baseline in both halves, and full-period CAGR at most 2 points a year below baseline. |
| H2 | **Market filter**: the whole portfolio goes to cash when the equal-weight index of the 24 is below its 200-day average. | Time-series momentum on the market; protects in bear markets. | Same as H1. |
| H3 | **Fixed stop loss hurts**: selling a stock 15% below its entry price (re-entry after 21 days) lowers the Sharpe ratio. | Focus test: 10 stop losses in the top-ESG basket, bought back higher. | Stop-loss Sharpe below no-stop Sharpe for ≥ 60% of the 24 stocks, in both halves. |
| H4 | **Low volatility**: weighting by 1 / (60-day volatility) beats equal weight on Sharpe. | Low-volatility anomaly (Baker, Bradley & Wurgler 2011). | Sharpe above baseline in both halves and full period. |
| H5 | **12-1 momentum**: holding the 8 stocks with the best return over the last 12 months excluding the last month beats equal weight on Sharpe. | Jegadeesh & Titman (1993); the robust form of momentum. Our 3-month momentum showed no skill. | Sharpe above baseline in both halves and full period. |
| H6 | **Short-term reversal**: holding the 8 worst stocks of the last month beats equal weight on Sharpe. | Jegadeesh (1990). | Sharpe above baseline in both halves and full period. |
| H7 | **Trade less**: the team's own score (starting weights, no news) rebalanced every 21 trading days has a higher Sharpe than the same score every 5 days. | Our backtests: 240–600 trades, whipsaw. | Sharpe of 21-day version ≥ 5-day version in both halves. |
| H8 | **The team's score has no edge**: holding the top 12 by the team's score does not beat equal weight on Sharpe. | Brain 1.2 found no signal with t > 1. | "Confirmed" if the Sharpe difference vs baseline is below 0.10 in at least one half (i.e. no consistent edge). |

Results go to `research/RESULTS.md`, including the hypotheses that fail.
