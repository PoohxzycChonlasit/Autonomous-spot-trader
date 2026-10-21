"""T-039 ENGINEERING_TEST: corrective mock-only lifecycle (supersedes T-037 defects 1-3).
No network, no keys, no exchange, no state.db/config. T-037 artifacts untouched."""
import json, os
from decimal import Decimal as D

class ExchangeError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code
class NetworkTimeout(Exception): pass

class MockExchange:
    def __init__(self, opening=None):
        self.orders = {}; self.by_client = {}
        self.balances = dict(opening or {"USDT": D("100"), "BTC": D("0")})
        self.fail_next = None; self.drop_ack = False; self.seq = 0
        self.hidden_until_query = {}   # client_id -> number of -2013 replies before order becomes visible
        self.new_order_calls = 0; self.query_calls = 0
    def new_order(self, client_id, symbol, side, qty, price):
        self.new_order_calls += 1
        if self.fail_next:
            f, self.fail_next = self.fail_next, None
            if f == "timeout": raise NetworkTimeout("timeout")
            raise ExchangeError(*f)
        if client_id in self.by_client: raise ExchangeError(-2010, "Duplicate order sent.")
        if qty * price < D("5"): raise ExchangeError(-1013, "Filter failure: NOTIONAL")
        self.seq += 1
        o = {"orderId": self.seq, "clientOrderId": client_id, "symbol": symbol, "side": side,
             "origQty": qty, "executedQty": D("0"), "price": price, "status": "NEW"}
        self.orders[self.seq] = o; self.by_client[client_id] = o
        if self.drop_ack: self.drop_ack = False; raise NetworkTimeout("ack lost after accept")
        return dict(o)
    def fill(self, client_id, qty):
        o = self.by_client[client_id]; o["executedQty"] += qty
        sign = D(1) if o["side"] == "BUY" else D(-1)
        self.balances["USDT"] -= sign * qty * o["price"]; self.balances["BTC"] += sign * qty
        o["status"] = "FILLED" if o["executedQty"] == o["origQty"] else "PARTIALLY_FILLED"
    def cancel(self, client_id):
        o = self.by_client.get(client_id)
        if not o: raise ExchangeError(-2011, "Unknown order sent.")
        if o["status"] == "FILLED": raise ExchangeError(-2011, "Order already filled")
        o["status"] = "CANCELED"; return dict(o)
    def query(self, client_id):
        self.query_calls += 1
        n = self.hidden_until_query.get(client_id, 0)
        if n > 0:
            self.hidden_until_query[client_id] = n - 1
            raise ExchangeError(-2013, "Order does not exist.")
        o = self.by_client.get(client_id)
        if not o: raise ExchangeError(-2013, "Order does not exist.")
        return dict(o)
    def account(self): return dict(self.balances)

class OrderManager:
    TERMINAL = {"FILLED", "CANCELED", "REJECTED", "EXPIRED"}
    HOLD = {"UNKNOWN_HOLD", "NOT_PLACED"}   # require Risk / human; never auto-resubmitted
    def __init__(self, ex, journal_path, max_query_attempts=3, retry_interval_s=1.0, sleep=None):
        self.ex = ex; self.path = journal_path; self.j = {}
        self.max_query_attempts = max_query_attempts; self.retry_interval_s = retry_interval_s
        self.sleep = sleep or (lambda s: None)   # injected; mock tests never really sleep
        self.halted = False; self.halt_reason = None; self.escalations = []
        if os.path.exists(journal_path):
            with open(journal_path) as f: self.j = json.load(f)
    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f: json.dump(self.j, f, default=str)
        os.replace(tmp, self.path)
    def _guard(self):
        if self.halted: raise RuntimeError("HALTED: " + str(self.halt_reason))
    def intent(self, client_id, symbol, side, qty, price):
        self._guard()
        if client_id in self.j: return self.j[client_id]
        self.j[client_id] = {"state": "INTENT", "symbol": symbol, "side": side,
                             "qty": str(qty), "price": str(price), "executedQty": "0"}
        self._save(); return self.j[client_id]
    def submit(self, client_id):
        self._guard()
        r = self.j[client_id]
        if r["state"] != "INTENT": return r
        r["state"] = "SUBMITTING"; self._save()
        try:
            a = self.ex.new_order(client_id, r["symbol"], r["side"], D(r["qty"]), D(r["price"]))
            r.update(state=a["status"], orderId=a["orderId"])
        except NetworkTimeout: r["state"] = "UNKNOWN"
        except ExchangeError as e:
            if e.code == -2010: r["state"] = "UNKNOWN"
            else: r.update(state="REJECTED", error=e.code)
        self._save(); return r
    def _apply(self, r, q):
        r.update(state=q["status"], orderId=q["orderId"], executedQty=str(q["executedQty"]))
    def reconcile(self, client_id):
        """Fix 3: bounded re-query on -2013. Exhausted -> UNKNOWN_HOLD + Risk escalation. Never NOT_PLACED, never resubmit."""
        r = self.j[client_id]
        if r["state"] in self.TERMINAL | self.HOLD: return r
        uncertain = r["state"] in ("UNKNOWN", "SUBMITTING")
        attempts = self.max_query_attempts if uncertain else 1
        for i in range(attempts):
            try:
                self._apply(r, self.ex.query(client_id)); r["query_attempts"] = i + 1
                self._save(); return r
            except ExchangeError as e:
                if e.code != -2013 or not uncertain: raise
                if i < attempts - 1: self.sleep(self.retry_interval_s)
        r.update(state="UNKNOWN_HOLD", query_attempts=attempts, escalated_to="Risk")
        self.escalations.append({"client_id": client_id, "to": "Risk", "reason": "-2013 after %d bounded queries" % attempts})
        self._save(); return r
    def risk_resolve_hold(self, client_id, approver):
        """Only an explicit Risk confirmation may move UNKNOWN_HOLD -> NOT_PLACED. Still no auto re-entry."""
        if approver != "Risk Officer": raise PermissionError("Risk confirmation required")
        r = self.j[client_id]
        if r["state"] != "UNKNOWN_HOLD": raise ValueError("not on hold")
        r.update(state="NOT_PLACED", resolved_by=approver); self._save(); return r
    def recover(self):
        for cid, r in self.j.items():
            if r["state"] not in self.TERMINAL | self.HOLD | {"INTENT"}: self.reconcile(cid)
        return self.j
    def cancel(self, client_id):
        """Fix 1: after cancel, query exchange so executedQty from partial fills is journaled."""
        r = self.j[client_id]
        try:
            self.ex.cancel(client_id)
            self._apply(r, self.ex.query(client_id))
        except ExchangeError: self.reconcile(client_id)
        self._save(); return r
    def balance_check(self, expected_btc=None, opening_btc=D("0")):
        """Fix 2: expected = opening + BUY executed - SELL executed. Any mismatch hard-halts new orders."""
        acct = self.ex.account()
        net = D(opening_btc)
        for r in self.j.values():
            q = D(r.get("executedQty", "0"))
            net += q if r["side"] == "BUY" else -q
        ok = acct["BTC"] == net and (expected_btc is None or D(expected_btc) == net)
        if not ok:
            self.halted = True
            self.halt_reason = "BALANCE_MISMATCH exchange=%s journal=%s expected=%s" % (acct["BTC"], net, expected_btc)
            self.escalations.append({"to": "Risk", "reason": self.halt_reason})
        return {"exchange_btc": acct["BTC"], "journal_btc": net, "expected": expected_btc,
                "match": ok, "halted": self.halted}
    def clear_halt(self, approver):
        if approver != "Risk Officer": raise PermissionError("Risk clearance required")
        self.halted = False; self.halt_reason = None
    def shutdown(self):
        self.halted = True; self.halt_reason = "SHUTDOWN"
        for cid, r in self.j.items():
            if r["state"] in ("NEW", "PARTIALLY_FILLED"): self.cancel(cid)
        self._save(); return self.j
