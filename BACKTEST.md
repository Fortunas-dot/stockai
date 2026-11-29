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

## Focus backtest: only 4-5 stocks (28 Nov 2026)

`python -m stockai focus --years 4`. Same data and costs. Claude's company research is not in it: Claude already
knows 2022-2026, so a backtest of it would cheat.

**A. Best 5:** every cycle hold only the team's top 5 of the 24 (20% each).
Team −0.8% vs buy & hold of all 24 +22.8%; max drawdown −26.1% vs −22.1%. Concentrating on the top 5 hurt.

**B. Fixed 5:** the team only works on 5 given stocks, compared with buying and holding those 5.

| Basket | Stocks | Team | Hold | Edge |
|---|---|---|---|---|
| top ESG | XYL, BEP, VWSYF, ASML, FSLR | −28.6% | +18.3% | −46.9% |
| random 1 | ALB, BEP, ETN, ISRG, TT | +62.8% | +39.1% | +23.7% |
| random 2 | ASML, AWK, FSLR, ON, SBAC | +20.4% | +9.2% | +11.2% |
| random 3 | ALB, ASML, DAR, JCI, NVO | +35.2% | +15.8% | +19.4% |
| random 4 | ALB, ASML, DHR, JCI, ON | +45.9% | +25.4% | +20.5% |
| random 5 | ALB, AWK, DHR, SBAC, TT | +31.8% | +1.1% | +30.7% |
| random 6 | ALB, DHR, ISRG, ON, SBAC | +33.6% | −15.4% | +48.9% |
| random 7 | AWK, BEP, ENPH, JCI, ON | −18.0% | −1.7% | −16.3% |
| random 8 | CRM, ENPH, ON, SBAC, VWSYF | −5.7% | −25.1% | +19.5% |
| random 9 | AWK, DAR, FSLR, SBAC, TT | +27.6% | +7.1% | +20.5% |
| random 10 | ASML, AWK, ON, SBAC, WM | +29.9% | +21.7% | +8.2% |
| random 11 | ALB, DAR, NEE, TSLA, VWSYF | −0.7% | −1.0% | +0.3% |
| random 12 | ETN, JCI, MSFT, ON, SBAC | +53.7% | +47.1% | +6.5% |

Team beat holding in 11 of 13 baskets, average edge +11.3% over 4 years, average max drawdown −20.9% vs −31.4%.
**But:** baskets with Albemarle (lithium, fell ~70%) averaged +23.9% edge; the 7 baskets without it averaged
**+0.4%**. The edge is almost all "got out of one collapsing stock". In the top-ESG basket the 15% stop loss sold
dips and bought back higher again and again (10 stop losses): −46.9%. 240-300 trades for 5 stocks is churn.

## Playbook 1.3: rebalance every 21 trading days (29 Nov 2026)

Same command, run one day later, so the 4-year window starts a day later and the numbers above are not directly
comparable (buy & hold is +29.1% in this window, +22.8% in the earlier one).

| | Total | Per year | Max drawdown | Volatility | Sharpe | Trades |
|---|---|---|---|---|---|---|
| Team (learning = frozen: the brain changed nothing) | +26.2% | +6.0% | −17.5% | 14.3% | 0.48 | 300 |
| Buy & hold, equal weight | +29.1% | +6.6% | −22.4% | 16.3% | 0.47 | – |

Half the trades of before (300 vs ~600). Same risk-adjusted return as buy & hold, 2.9 points less in total, with
a smaller drawdown. In line with H7: trading less does not hurt, but it does not create an edge either.
