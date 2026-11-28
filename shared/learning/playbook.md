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
- Weights move 25% of the way toward the measured skill, floor 2% and cap 40% each, after at least 30 judged predictions.
- Every change of belief = a new brain version (`data/brain_versions/`) with its reason in the journal.
- Weekly (Claude key): lessons + max 3 proposals in the dashboard. Owner accepts or dismisses.

## Known limits
- The simulator's synthetic news leads prices on purpose, so its returns prove the plumbing, not an edge.
- Free data (Yahoo, RSS) can lag or fail; the risk manager blocks trades on stale prices.

## Changelog
- 1.0 (28 Nov 2026) — first version.
