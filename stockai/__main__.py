"""Command line.

  python -m stockai serve [--demo] [--port 8790]   dashboard + 24/7 autopilot loop
  python -m stockai cycle [--demo]                 one full team cycle now
  python -m stockai review [--demo]                judge predictions, retrain the brain
  python -m stockai simulate --days 400            offline replay on synthetic prices (own data folder): shows the
                                                   whole loop, including the brain learning, in a minute
  python -m stockai backtest --years 4           real Yahoo prices, team with learning vs frozen weights vs
                                                   equal-weight buy-and-hold (data-backtest/report.json)
  python -m stockai status [--demo]
"""
import argparse
import json
import os
import shutil
import time

from . import config, market, store


def main(argv=None):
    ap = argparse.ArgumentParser(prog="stockai")
    ap.add_argument("cmd", choices=["serve", "cycle", "review", "simulate", "backtest", "focus", "research", "research2", "status"])
    ap.add_argument("--demo", action="store_true", help="synthetic prices and news, data in data-demo/")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8790)))
    ap.add_argument("--host", default="0.0.0.0" if os.environ.get("RAILWAY_ENVIRONMENT") else "127.0.0.1")
    ap.add_argument("--days", type=int, default=400)
    ap.add_argument("--years", type=float, default=4.0, help="backtest: years to replay (max ~4, 5y of data)")
    ap.add_argument("--every", type=int, default=5, help="simulate: trading cycle every N days")
    a = ap.parse_args(argv)

    if a.cmd == "research2":
        from . import research
        return research.run2()
    if a.cmd == "research":
        from . import research
        return research.run()
    if a.cmd == "focus":
        from . import backtest
        return backtest.run_focus(a.years, a.every)
    if a.cmd == "backtest":
        from . import backtest
        return backtest.run(a.years, a.every)
    if a.cmd == "simulate":
        os.environ["STOCKAI_DIR"] = str(config.ROOT / "data-sim")
        shutil.rmtree(config.data_dir(), ignore_errors=True)
        return simulate(a.days, a.every)
    if a.demo:
        os.environ.setdefault("STOCKAI_DIR", str(config.ROOT / "data-demo"))
        market.MODE["demo"] = True
    from . import orchestrator
    if a.cmd == "cycle":
        r = orchestrator.cycle("manual")
        print(r.get("message") or r.get("error"))
    elif a.cmd == "review":
        print(json.dumps(orchestrator.review("manual"), indent=1))
    elif a.cmd == "status":
        print(json.dumps(orchestrator.metrics(), indent=1))
    elif a.cmd == "serve":
        from . import server
        server.run(a.port, a.host)


def simulate(days, every):
    market.MODE["demo"] = True
    from . import brain, orchestrator
    s = config.settings()
    start = time.time() - days * 86400
    print(f"Simulating {days} days on synthetic prices, cycle every {every} days, horizon {s['horizon_days']} days")
    d = 0
    while d <= days:
        store.CLOCK["t"] = start + d * 86400
        if time.gmtime(store.CLOCK["t"]).tm_wday < 5:
            orchestrator.cycle("simulation")
            orchestrator.review("simulation")
        d += every
    store.CLOCK["t"] = None
    m = orchestrator.metrics()
    b = brain.load()
    print(json.dumps({"metrics": m, "weights": b["weights"], "skill": b["skill"]}, indent=1))
    idx = store.load("brain_versions/index.json", []) or []
    print(f"brain versions: {len(idx)}")
    for v in idx[-5:]:
        print(f"  v{v['version']} {v['day']}: {v['why'][:140]}")
    return m


if __name__ == "__main__":
    main()
