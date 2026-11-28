# Playbook — version 1.0

The team's current method. The brain's signal weights retrain themselves (see `stockai/brain.py`); everything else
in here changes only by the owner, ideally after the reviewer's proposal plus a simulation or paper result.

## Cycle (every 6 hours on autopilot)
1. News scout reads headlines (14-day memory), scores tone and ESG controversy.
2. Quant + ESG analysts compute 7 signals per stock, scaled against the universe (-1..1).
3. Score = brain-weighted sum. Every score goes to the prediction ledger.
4. Portfolio manager: top 12 with score >= 0.10, holdings kept while >= -0.10, weights by score, caps applied.
5. Risk manager checks and trims; trader executes (paper) or the owner approves (live).

## Learning (reviewer, daily)
- Predictions are judged after 20 days: stock return minus the universe average.
- Per signal: information coefficient (IC) over the last 1,500 judged predictions.
- Only signals with clear evidence (t >= 2) gain weight; the rest drift to the 2% floor; cap 40%.
- New weights are tested on the latest 30% of judged predictions (not trained on) and adopted only if better.
  A rejected change is retried only after 30 more judged predictions. Adopted changes get a follow-up.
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
