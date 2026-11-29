# Playbook — version 1.4

The team's current method. The brain's signal weights retrain themselves (see `stockai/brain.py`); everything else
in here changes only by the owner, ideally after the reviewer's proposal plus a simulation or paper result.

## Cycle (every 6 hours on autopilot)
1. News scout reads headlines (14-day memory), scores tone and ESG controversy.
2. Quant + ESG analysts compute 7 signals per stock, scaled against the universe (-1..1).
3. Score = brain-weighted sum. Every score goes to the prediction ledger.
4. Portfolio manager, only every 21 trading days (stop loss any day): top 12 with score >= 0.10, holdings kept while >= -0.10, weights by score, caps applied.
5. Risk manager checks and trims; trader executes (paper) or the owner approves (live).

## Learning (reviewer, daily)
- Predictions are judged after 20 days: stock return minus the universe average.
- Evidence per independent period (prediction moments >= 20 days apart, no overlapping days): per period the IC
  across the stocks; skill = mean IC, t over the periods.
- No weight moves before 12 independent periods (~8 months). Starting weights are the prior: t >= 2 on the
  older 70% of periods gains weight, t <= -2 loses weight, anything else drifts back to the start; cap 40%.
- Tested on the newest 30% of periods (unseen), adopted only if better. A rejected change waits 3 more periods.
  Adopted changes get a follow-up after 6 new periods.
- Every change of belief = a new brain version (`data/brain_versions/`) with its reason in the journal.
- Post-mortem per closed position; daily reflection; weekly reflection (Claude: lessons + max 3 proposals).
- Knowledge base: online sources read twice a day; Learn turns an item into lessons and proposals.

## Known limits
- The simulator's synthetic news leads prices on purpose, so its returns prove the plumbing, not an edge.
- Free data (Yahoo, RSS) can lag or fail; the risk manager blocks trades on stale prices.

## Changelog
- 1.0 (28 Nov 2026) — first version.
- 1.1 (28 Nov 2026) — weights move only on clear evidence and after a held-out test (backtest showed the
  1.0 brain chased noise); reflections, improvement moments and the knowledge base added.
- 1.2 (28 Nov 2026) — evidence counted per independent period and starting weights as prior: 1.1 counted
  overlapping predictions as separate evidence and lost money in the backtest (+7.7% vs +23.7%). See BACKTEST.md.
- 1.3 (29 Nov 2026) — rebalance every 21 trading days instead of every cycle. Pre-registered hypothesis H7
  passed on 9 years of prices (Sharpe +0.045 / +0.033 in both halves, half the turnover). See research/RESULTS.md.
- 1.4 (29 Nov 2026) — research round 2 with dividends: H7 did not hold (5 days scored slightly better than 21).
  The 21-day rebalance stays to halve trading costs on the 100 euro test account, not for an edge. Paper account
  100 euro, min order 2, fee_fixed per trade configurable. Only robust finding so far: equal weight + regular
  rebalance (H10). See research/RESULTS-2.md.
