"""T-037 ENGINEERING_TEST: mock-only order lifecycle model. No network, no keys, no exchange."""
import json, os
from decimal import Decimal as D

class ExchangeError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code
class NetworkTimeout(Exception): pass

class MockExchange:
    """In-memory stand-in for a spot exchange. Never touches the network."""
    def __init__(self):
        self.orders = {}; self.by_client = {}; self.balances = {"USDT": D("100"), "BTC": D("0")}
        self.fail_next = None; self.drop_ack = False; self.seq = 0
    def new_order(self, client_id, symbol, side, qty, price):
        if self.fail_next:
            f, self.fail_next = self.fail_next, None
            if f == "timeout": raise NetworkTimeout("timeout")
            raise ExchangeError(*f)
        if client_id in self.by_client:
            raise ExchangeError(-2010, "Duplicate order sent.")
        if qty * price < D("5"): raise ExchangeError(-1013, "Filter failure: NOTIONAL")
        self.seq += 1
        o = {"orderId": self.seq, "clientOrderId": client_id, "symbol": symbol, "side": side,
             "origQty": qty, "executedQty": D("0"), "price": price, "status": "NEW"}
        self.orders[self.seq] = o; self.by_client[client_id] = o
        if self.drop_ack: self.drop_ack = False; raise NetworkTimeout("ack lost after accept")
        return dict(o)
    def fill(self, client_id, qty):
        o = self.by_client[client_id]; o["executedQty"] += qty
        self.balances["USDT"] -= qty * o["price"]; self.balances["BTC"] += qty
        o["status"] = "FILLED" if o["executedQty"] == o["origQty"] else "PARTIALLY_FILLED"
    def cancel(self, client_id):
        o = self.by_client.get(client_id)
        if not o: raise ExchangeError(-2011, "Unknown order sent.")
        if o["status"] == "FILLED": raise ExchangeError(-2011, "Order already filled")
        o["status"] = "CANCELED"; return dict(o)
    def query(self, client_id):
        o = self.by_client.get(client_id)
        if not o: raise ExchangeError(-2013, "Order does not exist.")
        return dict(o)
    def account(self): return dict(self.balances)

class OrderManager:
    """Journal-first lifecycle. Uncertain orders are reconciled by query, never blindly resubmitted."""
    TERMINAL = {"FILLED", "CANCELED", "REJECTED", "EXPIRED"}
    def __init__(self, ex, journal_path):
        self.ex = ex; self.path = journal_path; self.j = {}; self.halted = False
        if os.path.exists(journal_path):
            with open(journal_path) as f: self.j = json.load(f)
    def _save(self):
        tmp = self.path + ".tmp"; 
        with open(tmp, "w") as f: json.dump(self.j, f, default=str)
        os.replace(tmp, self.path)
    def intent(self, client_id, symbol, side, qty, price):
        if self.halted: raise RuntimeError("HALTED")
        if client_id in self.j: return self.j[client_id]          # idempotent intent
        self.j[client_id] = {"state": "INTENT", "symbol": symbol, "side": side,
                             "qty": str(qty), "price": str(price)}
        self._save(); return self.j[client_id]
    def submit(self, client_id):
        r = self.j[client_id]
        if r["state"] != "INTENT": return r                        # never resubmit
        r["state"] = "SUBMITTING"; self._save()
        try:
            a = self.ex.new_order(client_id, r["symbol"], r["side"], D(r["qty"]), D(r["price"]))
            r.update(state=a["status"], orderId=a["orderId"])
        except NetworkTimeout:
            r["state"] = "UNKNOWN"                                  # outcome uncertain
        except ExchangeError as e:
            if e.code == -2010: r["state"] = "UNKNOWN"             # duplicate: exchange already has it
            else: r.update(state="REJECTED", error=e.code)
        self._save(); return r
    def reconcile(self, client_id):
        r = self.j[client_id]
        if r["state"] in self.TERMINAL: return r
        try:
            q = self.ex.query(client_id)
            r.update(state=q["status"], orderId=q["orderId"], executedQty=str(q["executedQty"]))
        except ExchangeError as e:
            if e.code == -2013 and r["state"] in ("UNKNOWN", "SUBMITTING"):
                r["state"] = "NOT_PLACED"                           # confirmed absent; human decides re-entry
            else: raise
        self._save(); return r
    def recover(self):
        """On restart: reconcile every non-terminal order; never auto-resubmit."""
        for cid, r in self.j.items():
            if r["state"] not in self.TERMINAL | {"NOT_PLACED", "INTENT"}:
                self.reconcile(cid)
        return self.j
    def cancel(self, client_id):
        try: self.ex.cancel(client_id); self.j[client_id]["state"] = "CANCELED"
        except ExchangeError: self.reconcile(client_id)
        self._save(); return self.j[client_id]
    def balance_check(self, expected_btc):
        acct = self.ex.account()
        filled = sum(D(r.get("executedQty", "0")) for r in self.j.values())
        return {"exchange_btc": acct["BTC"], "journal_btc": filled, "expected": expected_btc,
                "match": acct["BTC"] == filled == expected_btc}
    def shutdown(self):
        self.halted = True
        for cid, r in self.j.items():
            if r["state"] in ("NEW", "PARTIALLY_FILLED"): self.cancel(cid)
        self._save(); return self.j
