# Hypotheses round 2 (written and committed before any test ran)

Pre-registered on 29 Nov 2026, after round 1 (`RESULTS.md`).

## What changes from round 1
- **Dividends included:** Yahoo's adjusted closes. Round 1 used plain closes, which understates dividend payers
  (utilities, water). Round 1's H1–H8 are re-run on adjusted data as a check.
- **Two datasets, both must agree:**
  - **A. 10 years** (Nov 2016 – Nov 2026), all 24 stocks, split in two halves (as round 1).
  - **B. Long history** (Jan 2000 – Nov 2026): daily since 2000 for every stock that existed; a stock joins after
    260 days of history, tests start once 10 stocks are available. Contains the 2000–2002 and 2008–2009 crashes.
    Split in two halves as well.
- Survivor bias is larger in B (these companies are known winners of 26 years). Absolute returns are meaningless;
  only differences between strategies on the same stocks count.
- Same engine: decide on close *t*, trade on close *t+1*, 0.10% cost per euro traded.

## Pass rule for every hypothesis
It must pass its rule on **both halves of A and both halves of B** (4 out of 4). Two rounds and 15+ tests on one set
of stocks make a lucky pass likely; 4 independent-ish periods, two of them containing major crashes, make it much less
likely. Anything else is "not proven".

## The hypotheses

| # | Hypothesis | Where it comes from | Rule per period |
|---|---|---|---|
| H9 | **Rebalance even less**: equal weight rebalanced every 63 trading days (quarterly) has a Sharpe at least as high as every 21 days. | H7 passed: less trading was better. Does it continue? | Sharpe(63d) ≥ Sharpe(21d) − 0.01 |
| H10 | **Rebalancing helps**: equal weight rebalanced every 21 days beats buying once and never rebalancing on Sharpe. | Rebalancing premium (sell what rose, buy what fell, keep diversification). | Sharpe(21d) > Sharpe(never) |
| H11 | **Diversification wins**: holding all stocks equally beats holding only the top 5, top 8 or top 12 by the team's score. | Focus test: concentration hurt (−0.8% vs +22.8%). | Sharpe(EW all) > Sharpe(top k) for k = 5, 8 and 12 |
| H12 | **Volatility targeting**: scaling the equal-weight portfolio to 12% yearly volatility (60-day realised, capped at 100% invested, checked every 5 days) gives a higher Sharpe and a smaller drawdown. | Moreira & Muir (2017). Unlike H2 it reduces exposure gradually instead of all-or-nothing. | Sharpe higher **and** max drawdown smaller than EW |
| H13 | **Slow market filter**: the original Faber rule (invested only when the equal-weight index is above its 10-month average, checked monthly) cuts drawdown cheaply. H2 checked weekly on 200 days and failed; long history now includes 2000–02 and 2008. | Faber (2007). | Max drawdown ≥ 25% smaller than EW **and** CAGR at most 2 points a year lower |
| H14 | **52-week high**: the 8 stocks closest to their 52-week high beat equal weight on Sharpe. | George & Hwang (2004). | Sharpe higher than EW |
| H15 | **Halloween effect**: invested November–April, cash May–October beats always invested on Sharpe. | Bouman & Jacobsen (2002), "Sell in May". | Sharpe higher than EW |

Plus the **round 1 re-run on adjusted closes (dataset A only)**: does any verdict of H1–H8 flip?

Results go to `research/RESULTS-2.md`, including what fails. What passes may be proposed for the playbook; what fails
is written down so it is not tried again.
