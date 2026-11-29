# Results round 2

Run 29 Nov 2026 with `python -m stockai research2` (raw numbers: `research/results-2.json`). Rules:
`HYPOTHESES-2.md`, committed before the run (b61bf63). Prices adjusted for dividends.
- **A. 10 years:** 11 Dec 2017 – 27 Nov 2026, halves split around May 2022.
- **B. Long history:** 12 Jan 2001 – 27 Nov 2026, halves split at 19 Dec 2013 (half 1 contains 2001–02 and 2008–09).
A hypothesis passes only when it holds in all 4 halves.

| | A half 1 | A half 2 | B half 1 | B half 2 | Verdict |
|---|---|---|---|---|---|
| H9 quarterly ≥ monthly rebalance (Sharpe diff) | −0.03 | −0.08 | +0.03 | +0.01 | **Fail** |
| H10 monthly rebalance > buy once (Sharpe diff) | +0.01 | +0.72 | +0.16 | +0.27 | **Pass** |
| H11 all 24 > top 5 / 8 / 12 by team score | yes | yes | no (all three lose) | no (top 12 wins) | **Fail** |
| H12 volatility target 12%: Sharpe up and drawdown down | Sharpe −0.23 | Sharpe −0.16 | Sharpe +0.11 | Sharpe −0.15 | **Fail** |
| H13 slow market filter (Faber): DD ≥25% smaller, CAGR ≤2 pts lower | DD 0.80×, −6.1 pts | DD 1.12×, −10.4 pts | DD 0.74×, −4.2 pts | DD 1.03×, −6.2 pts | **Fail** |
| H14 52-week high top 8 (Sharpe diff) | −0.26 | −0.15 | −0.19 | −0.25 | **Fail** |
| H15 Halloween, Nov–Apr only (Sharpe diff) | −0.75 | −0.26 | +0.06 | −0.44 | **Fail** |

Worth knowing although it failed its rule: **volatility targeting lowered the max drawdown in all 4 halves**
(−25% vs −35%, −19% vs −21%, −31% vs −55%, −26% vs −33%), at the price of a lower Sharpe in 3 of 4 and much less
return (CAGR 10–12% vs 18–19%). It is a way to buy calm, not return.

## Round 1 re-run with dividends included (dataset A)
Every verdict stayed the same **except H7, which flipped**: with dividends included, trading every 5 days scored a
slightly *higher* Sharpe than every 21 days (−0.06 / −0.05). H7 was not robust; the difference was noise either way.
The 21-day rebalance (playbook 1.3) stays, but for a different reason: it halves the number of trades, and with a
small account every trade has a cost (below). H8 (the team's score has no consistent edge) is confirmed again.

## Costs on a 100 euro account (extra test, not pre-registered)
Same engine, 100 euro start, monthly rebalance, 2 euro minimum order, A dataset:

| Strategy | €0 per trade | €1 per trade |
|---|---|---|
| Equal weight, all 24 | +19.3%/yr (91 trades in 9 yr) | +10.9%/yr |
| Team, top 12 | +19.1%/yr (685 trades) | account eaten by fees |
| Team, top 5 | +19.4%/yr (560 trades) | account eaten by fees |

With 100 euro, a fixed fee per trade decides everything: an active strategy only makes sense at a broker without
a fixed fee per order, with fractional shares.

## Conclusion after two rounds (15 hypotheses)
- **The only robust result: hold all stocks in equal weight and rebalance regularly (H10).** It beat buying once in
  all 4 halves, and nothing the team does beat it consistently: not its own score (H8, H11), not the classic factors
  (H4, H5, H6, H14), not timing (H1, H2, H13, H15), not volatility targeting (H12).
- The things that reduce drawdowns (trend, market filter, volatility target) all cost far more return than they save.
- Survivor bias is large (today's winners, especially over 26 years); it does not change the comparisons much,
  because every strategy uses the same stocks.
