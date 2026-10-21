"""T-041 ENGINEERING_TEST: lifecycle_v4 = T-040 lifecycle_v3 + deterministic idempotent client order ids
+ persistent per-intent lock (no new submit for an intent while any of its orders is UNKNOWN/ambiguous).
No network, no keys, no real exchange, no state.db/config. T-037..T-040 untouched."""
import json, os, sqlite3, uuid, time, hashlib
from decimal import Decimal as D

class ExchangeError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code
class NetworkTimeout(Exception): pass
class IntentBlocked(RuntimeError):
    """Raised instead of calling the exchange when the intent has an unresolved ambiguous order."""

def intent_key(symbol, side, qty, price, intent_id=None):
    """Deterministic intent fingerprint. With intent_id it is the id; else symbol/side/qty/price."""
    if intent_id is not None: return "id:" + str(intent_id)
    return "px:%s|%s|%s|%s" % (symbol, side, D(str(qty)).normalize(), D(str(price)).normalize())

def client_order_id(intent_id, symbol, side, qty, price):
    """Deterministic, exchange-safe (<=36 chars, [A-Za-z0-9_-]) client order id derived from the intent."""
    raw = "|".join([str(intent_id), symbol, side, str(D(str(qty)).normalize()), str(D(str(price)).normalize())])
    return "i41-" + hashlib.sha256(raw.encode()).hexdigest()[:32]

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
    def __init__(self, ex, journal_path, approvals_db=None, task_id="T-013", max_query_attempts=3, retry_interval_s=1.0, sleep=None):
        self.ex = ex; self.path = journal_path; self.j = {}
        self.max_query_attempts = max_query_attempts; self.retry_interval_s = retry_interval_s
        self.sleep = sleep or (lambda s: None)   # injected; mock tests never really sleep
        self.halted = False; self.halt_reason = None; self.halt_id = None; self.halted_at = None
        self.escalations = []; self.consumed_approvals = []
        self.task_id = task_id; self.approvals_db = approvals_db
        self.state_path = journal_path + ".halt.json"
        if os.path.exists(journal_path):
            with open(journal_path) as f: self.j = json.load(f)
        if os.path.exists(self.state_path):
            with open(self.state_path) as f: st = json.load(f)
            for k in ("halted", "halt_reason", "halt_id", "halted_at", "escalations", "consumed_approvals"):
                setattr(self, k, st[k])
    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f: json.dump(self.j, f, default=str)
        os.replace(tmp, self.path)
    def _save_state(self):
        st = {k: getattr(self, k) for k in ("halted", "halt_reason", "halt_id", "halted_at", "escalations", "consumed_approvals")}
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as f: json.dump(st, f, default=str)
        os.replace(tmp, self.state_path)
    def _halt(self, reason):
        self.halted = True; self.halt_reason = reason; self.halt_id = uuid.uuid4().hex; self.halted_at = time.time()
        self.escalations.append({"to": "Risk", "reason": reason, "halt_id": self.halt_id})
        self._save_state()
    def _read_approval(self, approval_id):
        """Read-only lookup. Execution never writes approvals (connection opened mode=ro)."""
        if not self.approvals_db or not isinstance(approval_id, int): return None
        con = sqlite3.connect("file:%s?mode=ro" % self.approvals_db, uri=True)
        try:
            return con.execute("SELECT id, task_id, role, ts, halt_id, halt_reason, scope FROM risk_approvals WHERE id=?",
                               (approval_id,)).fetchone()
        finally: con.close()
    def _verify(self, approval_id, scope, ref_id, reason, since):
        row = self._read_approval(approval_id)
        if row is None: raise PermissionError("no Risk approval record")
        aid, task, role, ts, a_ref, a_reason, a_scope = row
        if aid in self.consumed_approvals: raise PermissionError("approval already used")
        if role != "Risk Officer" or task != self.task_id or a_scope != scope: raise PermissionError("approval role/task/scope mismatch")
        if a_ref != ref_id or a_reason != reason: raise PermissionError("approval does not match this halt/hold")
        if since is not None and ts < since: raise PermissionError("approval predates the event")
        self.consumed_approvals.append(aid)
    def _guard(self):
        if self.halted: raise RuntimeError("HALTED: " + str(self.halt_reason))
    AMBIGUOUS = {"SUBMITTING", "UNKNOWN", "UNKNOWN_HOLD"}   # per-intent lock while any order is in these states
    def intent(self, client_id, symbol, side, qty, price, intent_id=None):
        self._guard()
        if client_id in self.j: return self.j[client_id]
        self.j[client_id] = {"state": "INTENT", "symbol": symbol, "side": side,
                             "qty": str(qty), "price": str(price), "executedQty": "0",
                             "intent_key": intent_key(symbol, side, qty, price, intent_id)}
        self._save(); return self.j[client_id]
    def place(self, intent_id, symbol, side, qty, price):
        """Idempotent: same intent -> same client order id -> at most one exchange call."""
        cid = client_order_id(intent_id, symbol, side, qty, price)
        self.intent(cid, symbol, side, qty, price, intent_id=intent_id)
        return cid, self.submit(cid)
    def _key(self, cid):
        r = self.j[cid]
        return r.get("intent_key") or intent_key(r["symbol"], r["side"], r["qty"], r["price"])
    def intent_lock(self, client_id):
        """Other client ids of the same intent that are ambiguous. Derived from the persisted journal,
        so the lock survives restarts. Released only by reconcile (query) or risk_resolve_hold."""
        k = self._key(client_id)
        return [c for c, r in self.j.items() if c != client_id and r["state"] in self.AMBIGUOUS and self._key(c) == k]
    def submit(self, client_id):
        self._guard()
        r = self.j[client_id]
        if r["state"] != "INTENT": return r          # duplicate submit: no exchange call, no auto-retry
        lk = self.intent_lock(client_id)
        if lk:
            r["blocked_by"] = lk; self._save()
            raise IntentBlocked("BLOCKED: intent %s has unresolved order(s) %s" % (self._key(client_id), lk))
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
        r["hold_id"] = uuid.uuid4().hex; r["held_at"] = time.time()
        self.escalations.append({"client_id": client_id, "to": "Risk", "reason": "UNKNOWN_HOLD", "hold_id": r["hold_id"]})
        self._save(); self._save_state(); return r
    def risk_resolve_hold(self, client_id, approval_id):
        """UNKNOWN_HOLD -> NOT_PLACED only with a matching, unused Risk approval record. No auto re-entry."""
        r = self.j[client_id]
        if r["state"] != "UNKNOWN_HOLD": raise ValueError("not on hold")
        self._verify(approval_id, "resolve_hold", r.get("hold_id"), "UNKNOWN_HOLD", r.get("held_at"))
        r.update(state="NOT_PLACED", resolved_by_approval=approval_id); self._save(); self._save_state(); return r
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
            self._halt("BALANCE_MISMATCH exchange=%s journal=%s expected=%s" % (acct["BTC"], net, expected_btc))
        return {"exchange_btc": acct["BTC"], "journal_btc": net, "expected": expected_btc,
                "match": ok, "halted": self.halted}
    def clear_halt(self, approval_id):
        """Clear only with a Risk approval matching this halt_id + reason, newer than the halt, never reused."""
        if not self.halted: raise ValueError("not halted")
        self._verify(approval_id, "clear_halt", self.halt_id, self.halt_reason, self.halted_at)
        self.halted = False; self.halt_reason = None; self.halt_id = None; self.halted_at = None
        self._save_state()
    def shutdown(self):
        self._halt("SHUTDOWN")
        for cid, r in self.j.items():
            if r["state"] in ("NEW", "PARTIALLY_FILLED"): self.cancel(cid)
        self._save(); return self.j
