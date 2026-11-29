# Portfolio mandate

What every agent works within (the portfolio's "store brain"). The numbers are enforced in `stockai/config.py`
(`DEFAULT_SETTINGS`); when one changes, change it in both places and add a line to the playbook changelog.

## Goal
A sustainable, long-only equity portfolio that beats an equal-weight buy-and-hold of the same sustainable universe,
with lower drawdowns. Horizon: weeks to months, not day trading.

## Sustainable universe
- Only companies in `stockai/universe.py` or under "Extra tickers" below.
- Excluded activities: coal, oil sands, arctic drilling, tobacco, weapons, gambling, adult entertainment.
- ESG controversies in the news (fraud, forced labour, pollution, greenwashing ...) lower the ESG score; at 0.6 or
  higher no buying.

## Limits (risk manager)
- Max 10% per stock, max 30% per sector, at least 5% cash, max 12 holdings.
- Stop loss: sell at 15% below average cost.
- No new buys after equity fell 4% in a day, or when the price is older than 5 days.
- Max 8 orders per cycle; orders under 2 are skipped (100 euro test account).
- The portfolio is rebuilt every 21 trading days, to keep trading costs low (research H7 did not hold up with
  dividends included, so this is about costs, not an edge). In between, only the stop loss may trade; news and scores are still read every cycle.

## Money and approvals
- Default: local paper account (fake money).
- Real money only with `broker = "alpaca"`, a live Alpaca URL **and** `live_trading = True` in code. Then every
  order waits for the owner's Approve in the dashboard. Live keys without `live_trading`: every order is refused.
- Never leverage, shorting, options, crypto, or margin.

## Extra tickers
Add lines as `- TICKER | Name | Sector | Theme | ESG 0..1`. Names with an excluded activity are ignored.
