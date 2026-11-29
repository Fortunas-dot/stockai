"""Trader's hands: where orders go.

- PaperBroker (default): a local account in <data>/portfolio.json. Fills at the last close + 0.05% slippage + the
  fixed fee from config (fee_fixed). Fractional shares. No real money ever moves.
- AlpacaBroker: Alpaca's trading API. Keys in <data>/keys.env: ALPACA_KEY_ID, ALPACA_SECRET_KEY and
  ALPACA_BASE_URL (default https://paper-api.alpaca.markets = Alpaca's own paper account). A live account URL
  (https://api.alpaca.markets) only works together with settings live_trading=True, and then every order waits
  for the owner's approval in the dashboard (orchestrator.py enforces that, not the broker).
"""
import json
import os
import urllib.request

from . import ai, config, market, store

SLIPPAGE = 0.0005


class PaperBroker:
    name = "paper"

    def _load(self):
        acc = store.load("portfolio.json")
        if not acc:
            acc = {"cash": config.settings()["starting_cash"], "positions": {}, "trades": [], "equity": [],
                   "start": store.now(), "start_cash": config.settings()["starting_cash"]}
            store.save("portfolio.json", acc)
        return acc

    def account(self):
        acc = self._load()
        pos = {}
        value = 0.0
        for tk, p in acc["positions"].items():
            price, _ = market.last_price(tk)
            price = price or p["avg_cost"]
            pos[tk] = {"qty": p["qty"], "avg_cost": p["avg_cost"], "price": price, "value": p["qty"] * price,
                       "opened": p.get("opened")}
            value += p["qty"] * price
        return {"cash": acc["cash"], "equity": acc["cash"] + value, "positions": pos, "broker": self.name,
                "start_cash": acc.get("start_cash"), "start": acc.get("start")}

    def submit(self, order):
        acc = self._load()
        tk, side = order["ticker"], order["side"]
        price, _ = market.last_price(tk)
        if not price:
            return {"ok": False, "error": "no price"}
        fill = price * (1 + SLIPPAGE if side == "buy" else 1 - SLIPPAGE)
        if side == "buy":
            amount = min(order["amount"], acc["cash"] - config.settings()["fee_fixed"])
            if amount <= 0:
                return {"ok": False, "error": "not enough cash"}
            qty = amount / fill
            p = acc["positions"].get(tk, {"qty": 0.0, "avg_cost": 0.0, "opened": store.now(),
                                          "thesis": order.get("thesis")})
            p["avg_cost"] = (p["qty"] * p["avg_cost"] + qty * fill) / (p["qty"] + qty)
            p["qty"] += qty
            acc["positions"][tk] = p
            acc["cash"] -= amount + config.settings()["fee_fixed"]
        else:
            p = acc["positions"].get(tk)
            if not p:
                return {"ok": False, "error": "no position"}
            qty = min(p["qty"], order["amount"] / fill) if order.get("amount") else p["qty"]
            if p["qty"] - qty < 1e-6 or (p["qty"] - qty) * fill < 1:
                qty = p["qty"]
            acc["cash"] += qty * fill - config.settings()["fee_fixed"]
            pnl = (fill - p["avg_cost"]) * qty
            p["qty"] -= qty
            closed = p["qty"] <= 1e-9
            if closed:
                del acc["positions"][tk]
            order["pnl"] = round(pnl, 2)
            exit_info = {"avg_cost": p["avg_cost"], "opened": p.get("opened"), "thesis": p.get("thesis"),
                         "closed": closed}
        tr = {"t": store.now(), "day": store.day(), "ticker": tk, "side": side, "qty": round(qty, 6),
              "price": round(fill, 4), "value": round(qty * fill, 2), "fee": config.settings()["fee_fixed"], "pnl": order.get("pnl"),
              "why": order.get("why", ""), "order_id": order.get("id")}
        acc["trades"].append(tr)
        store.save("portfolio.json", acc)
        # the reviewer needs the entry (cost, day, thesis) for the post-mortem; not stored twice in trades
        return {"ok": True, "fill": dict(tr, **exit_info) if side == "sell" else tr}

    def mark(self):
        """Store today's equity (one point per day) for the equity curve and the daily loss halt."""
        acc = self._load()
        a = self.account()
        day = store.day()
        if acc["equity"] and acc["equity"][-1]["day"] == day:
            acc["equity"][-1].update({"equity": round(a["equity"], 2), "t": store.now()})
        else:
            acc["equity"].append({"day": day, "t": store.now(), "equity": round(a["equity"], 2)})
        store.save("portfolio.json", acc)
        return acc["equity"]


class AlpacaBroker:
    name = "alpaca"

    def __init__(self):
        ai._load_keys()
        self.base = os.environ.get("ALPACA_BASE_URL", "https://paper-api.alpaca.markets").rstrip("/")
        self.key = os.environ.get("ALPACA_KEY_ID")
        self.secret = os.environ.get("ALPACA_SECRET_KEY")
        if not (self.key and self.secret):
            raise RuntimeError("Alpaca keys missing: put ALPACA_KEY_ID and ALPACA_SECRET_KEY in data/keys.env")
        self.live = "paper-api" not in self.base

    def _req(self, method, path, body=None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret,
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode() or "null")

    def account(self):
        a = self._req("GET", "/v2/account")
        pos = {}
        for p in self._req("GET", "/v2/positions"):
            pos[p["symbol"]] = {"qty": float(p["qty"]), "avg_cost": float(p["avg_entry_price"]),
                                "price": float(p["current_price"]), "value": float(p["market_value"])}
        return {"cash": float(a["cash"]), "equity": float(a["equity"]), "positions": pos,
                "broker": "alpaca-live" if self.live else "alpaca-paper"}

    def submit(self, order):
        body = {"symbol": order["ticker"], "side": order["side"], "type": "market", "time_in_force": "day",
                "client_order_id": order["id"]}
        if order["side"] == "sell" and order.get("close_all"):
            try:
                r = self._req("DELETE", f"/v2/positions/{order['ticker']}")
                return {"ok": True, "fill": {"broker_order": r, "ticker": order["ticker"], "side": "sell"}}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        body["notional"] = str(round(order["amount"], 2))
        try:
            r = self._req("POST", "/v2/orders", body)
            return {"ok": True, "fill": {"broker_order_id": r.get("id"), "status": r.get("status"),
                                         "ticker": order["ticker"], "side": order["side"], "value": order["amount"],
                                         "t": store.now(), "day": store.day(), "why": order.get("why", "")}}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def mark(self):
        acc = store.load("alpaca_equity.json", []) or []
        a = self.account()
        day = store.day()
        if acc and acc[-1]["day"] == day:
            acc[-1]["equity"] = a["equity"]
        else:
            acc.append({"day": day, "t": store.now(), "equity": a["equity"]})
        store.save("alpaca_equity.json", acc)
        return acc


def get():
    return AlpacaBroker() if config.settings()["broker"] == "alpaca" else PaperBroker()
