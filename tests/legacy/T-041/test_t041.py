"""T-041 tests: virtual ledger risk rules + lifecycle_v4 idempotency/intent lock. Mock only."""
import os, tempfile, unittest, socket
from decimal import Decimal as D
import lifecycle_v4 as L
from virtual_ledger import VirtualLedger, RiskReject, LedgerHalted, round_down
def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net

class Ledger(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.p = os.path.join(self.d, "ledger.json"); self.v = VirtualLedger(self.p)
    def test_L1_starts_100_own_file(self):
        self.assertEqual(self.v.cash, D("100")); self.assertTrue(os.path.exists(self.p)); self.assertTrue(self.p.startswith(self.d))
    def test_L2_notional_bounds(self):
        ok = self.v.pretrade("BTCUSDT", 100000, 99000, 25); self.assertLessEqual(ok["notional"], D("27.78")); self.assertGreaterEqual(ok["notional"], 20)
        for n in (19.99, 10, 27.80, 30, 100):
            with self.assertRaises(RiskReject): self.v.pretrade("BTCUSDT", 100000, 99000, n)
        self.assertEqual(self.v.pretrade("BTCUSDT", 100000, 99000, 27.77)["notional"], D("27.00000"))  # rounds DOWN
        with self.assertRaises(RiskReject): self.v.pretrade("BTCUSDT", 100000, 99000, 27.78)  # > 0.50/0.018
    def test_L3_max_notional_formula_tightens_with_wider_stop(self):
        self.assertEqual(self.v.max_notional(D("0.01")), D("27.77"))  # 0.50/0.018 = 27.777 floored
        self.assertEqual(self.v.max_notional(D("0.017")), D("20.00"))
        with self.assertRaises(RiskReject): self.v.pretrade("BTCUSDT", 100000, 98300, 25)  # 1.7% stop: max 20
    def test_L4_stop_bounds(self):
        for stop in (99500, 99001, 98200, 95000):     # 0.5%, 0.999%, 1.8%, 5%
            with self.assertRaises(RiskReject): self.v.pretrade("BTCUSDT", 100000, stop, 22)
        self.v.pretrade("BTCUSDT", 100000, 99000, 22); self.v.pretrade("BTCUSDT", 100000, 98300, 20)
    def test_L5_risk_per_trade_le_050(self):
        a = self.v.pretrade("BTCUSDT", 100000, 99000, 27.7); self.assertLessEqual(a["risk"], D("0.50"))
    def test_L6_one_open_position_and_aggregate_cap(self):
        a = self.v.pretrade("BTCUSDT", 100000, 99000, 25); self.v.register(a, "c1")
        with self.assertRaises(RiskReject): self.v.pretrade("ETHUSDT", 3000, 2970, 25)
        v2 = VirtualLedger(os.path.join(self.d, "l2.json"))
        v2.positions["X"] = {"risk": "0.30", "qty": "0"}; import virtual_ledger as VL; VL.MAX_OPEN_POSITIONS = 2
        try:
            with self.assertRaises(RiskReject) as c: v2.pretrade("BTCUSDT", 100000, 99000, 25)   # 0.30+0.45 > 0.66
            self.assertIn("aggregate", str(c.exception))
        finally: VL.MAX_OPEN_POSITIONS = 1
    def test_L7_round_down_never_up(self):
        self.assertEqual(round_down(D("0.000279999"), D("0.00001")), D("0.00027"))
        self.assertEqual(round_down(D("0.0083999"), D("0.0001")), D("0.0083"))
        a = self.v.pretrade("ETHUSDT", 3000, 2970, 25.2); self.assertEqual(a["qty"], D("0.0084")); self.assertLessEqual(a["qty"] * 3000, D("25.2"))
        self.assertEqual(self.v.pretrade("BTCUSDT", 100000, 99000, 20.009)["qty"], D("0.00020"))
        with self.assertRaises(RiskReject): self.v.pretrade("BTCUSDT", 100000, 99000, 20.5 - 0.51)  # 19.99 -> below bar
    def test_L8_exchange_min_notional(self):
        with self.assertRaises(RiskReject) as c: self.v.pretrade("BTCUSDT", 100000, 99000, 4)
        self.assertIn("minNotional", str(c.exception))
    def test_L9_fees_default_and_stressed(self):
        self.v.apply_fill("c1", "BTCUSDT", "BUY", D("0.00025"), D("100000"))
        self.assertEqual(self.v.fees_paid, D("0.0375"))          # 25 * 0.15%
        s = VirtualLedger(os.path.join(self.d, "s.json"), stressed_fees=True)
        s.apply_fill("c1", "BTCUSDT", "BUY", D("0.00025"), D("100000")); self.assertEqual(s.fees_paid, D("0.075"))
        self.assertLess(s.max_notional(D("0.01")), self.v.max_notional(D("0.01")))
    def test_L10_pnl_realized_unrealized(self):
        self.v.apply_fill("c1", "BTCUSDT", "BUY", D("0.00025"), D("100000"))
        m = self.v.mark({"BTCUSDT": D("101000")}); self.assertEqual(m["unrealized"], D("0.25"))
        self.v.apply_fill("c2", "BTCUSDT", "SELL", D("0.00025"), D("101000"))
        self.assertEqual(self.v.realized, D("0.25") - D("0.0375") - D("0.037875"))
        self.assertEqual(self.v.cash, D("100") + self.v.realized); self.assertEqual(self.v.positions, {})
    def test_L11_gap_loss_breach_halts_and_persists(self):
        a = self.v.pretrade("BTCUSDT", 100000, 99000, 25); self.v.register(a, "c1")
        self.v.apply_fill("c1", "BTCUSDT", "BUY", a["qty"], D("100000"))
        self.v.apply_fill("c2", "BTCUSDT", "SELL", a["qty"], D("97000"))   # gap 3% past 1% stop
        self.assertTrue(self.v.halted); self.assertEqual(len(self.v.breaches), 1)
        v2 = VirtualLedger(self.p); self.assertTrue(v2.halted)
        with self.assertRaises(LedgerHalted): v2.pretrade("BTCUSDT", 100000, 99000, 25)
    def test_L12_normal_stop_loss_no_breach(self):
        self.v.apply_fill("c1", "BTCUSDT", "BUY", D("0.00025"), D("100000"))
        self.v.apply_fill("c2", "BTCUSDT", "SELL", D("0.00025"), D("99000")); self.assertFalse(self.v.halted)
    def test_L13_reconcile_with_lifecycle_fills_idempotent(self):
        ex = L.MockExchange(); om = L.OrderManager(ex, os.path.join(self.d, "j.json"))
        a = self.v.pretrade("BTCUSDT", 100000, 99000, 25)
        cid, r = om.place("I-1", "BTCUSDT", "BUY", a["qty"], a["entry"]); self.v.register(a, cid)
        ex.fill(cid, D("0.0001")); om.reconcile(cid); self.assertEqual(self.v.reconcile(om.j), 1)
        ex.fill(cid, D("0.00015")); om.reconcile(cid); self.v.reconcile(om.j); self.assertEqual(self.v.reconcile(om.j), 0)
        self.assertEqual(D(self.v.positions["BTCUSDT"]["qty"]), D("0.00025"))
        self.assertEqual(self.v.cash, D("100") - D("25") - D("0.0375"))   # ledger is truth, not ex.balances

class V4(unittest.TestCase):
    ARGS = ("BTCUSDT", "BUY", D("0.00025"), D("100000"))
    def setUp(self):
        self.jp = os.path.join(tempfile.mkdtemp(), "j.json"); self.ex = L.MockExchange(); self.om = L.OrderManager(self.ex, self.jp)
    def test_V1_client_id_deterministic(self):
        a = L.client_order_id("I-1", *self.ARGS); self.assertEqual(a, L.client_order_id("I-1", "BTCUSDT", "BUY", D("0.000250"), D("100000.0")))
        self.assertNotEqual(a, L.client_order_id("I-2", *self.ARGS)); self.assertLessEqual(len(a), 36)
    def test_V2_duplicate_place_one_exchange_call(self):
        c1, _ = self.om.place("I-1", *self.ARGS); c2, r = self.om.place("I-1", *self.ARGS)
        self.assertEqual(c1, c2); self.assertEqual(self.ex.new_order_calls, 1); self.assertEqual(r["state"], "NEW")
    def test_V3_duplicate_place_after_timeout_blocked_no_call(self):
        self.ex.fail_next = "timeout"; c, r = self.om.place("I-1", *self.ARGS); self.assertEqual(r["state"], "UNKNOWN")
        self.om.place("I-1", *self.ARGS); self.assertEqual(self.ex.new_order_calls, 1)
        self.om.intent("other", *self.ARGS, intent_id="I-1")
        with self.assertRaises(L.IntentBlocked): self.om.submit("other")
        self.assertEqual(self.ex.new_order_calls, 1)
    def test_V4_reconcile_by_client_id_releases_lock(self):
        self.ex.drop_ack = True; c, r = self.om.place("I-1", *self.ARGS); self.assertEqual(r["state"], "UNKNOWN")
        self.assertEqual(self.om.reconcile(c)["state"], "NEW"); self.assertEqual(self.ex.new_order_calls, 1)
        self.om.intent("n2", *self.ARGS, intent_id="I-1"); self.assertEqual(self.om.submit("n2")["state"], "NEW")
    def test_V5_hold_resolve_releases_lock_no_auto_retry(self):
        import sqlite3, time
        db = os.path.join(os.path.dirname(self.jp), "appr.db"); om = L.OrderManager(self.ex, self.jp, approvals_db=db)
        self.ex.fail_next = "timeout"; c, _ = om.place("I-1", *self.ARGS); self.assertEqual(om.reconcile(c)["state"], "UNKNOWN_HOLD")
        om.intent("n2", *self.ARGS, intent_id="I-1")
        with self.assertRaises(L.IntentBlocked): om.submit("n2")
        con = sqlite3.connect(db); con.execute("CREATE TABLE risk_approvals(id INTEGER PRIMARY KEY, task_id, role, ts REAL, halt_id, halt_reason, scope)")
        i = con.execute("INSERT INTO risk_approvals(task_id,role,ts,halt_id,halt_reason,scope) VALUES('T-013','Risk Officer',?,?,'UNKNOWN_HOLD','resolve_hold')",
                        (time.time(), om.j[c]["hold_id"])).lastrowid; con.commit(); con.close()
        om.risk_resolve_hold(c, i); self.assertEqual(self.ex.new_order_calls, 1)       # no automatic retry
        self.assertEqual(om.submit("n2")["state"], "NEW"); self.assertEqual(self.ex.new_order_calls, 2)  # explicit new submit only
    def test_V6_different_intent_not_blocked(self):
        self.ex.fail_next = "timeout"; self.om.place("I-1", *self.ARGS)
        _, r = self.om.place("I-2", *self.ARGS); self.assertEqual(r["state"], "NEW")
if __name__ == "__main__": unittest.main(verbosity=2)
