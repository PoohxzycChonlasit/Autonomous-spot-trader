import os, tempfile, unittest, socket
from decimal import Decimal as D
from lifecycle_v2 import MockExchange, OrderManager

def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net

class T039(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.jp = os.path.join(self.d, "j.json"); self.sleeps = []
        self.ex = MockExchange({"USDT": D("100"), "BTC": D("0.5")})
        self.om = OrderManager(self.ex, self.jp, max_query_attempts=3, retry_interval_s=2.0, sleep=self.sleeps.append)
    def _new(self, cid, side="BUY", qty="1.0", px="10"):
        self.om.intent(cid, "BTCUSDT", side, D(qty), D(px)); return self.om.submit(cid)
    # A
    def test_A_partial_fill_then_cancel_keeps_executedQty(self):
        self._new("c1"); self.ex.fill("c1", D("0.4"))
        r = self.om.cancel("c1")
        self.assertEqual(D(r["executedQty"]), D("0.4")); self.assertEqual(r["state"], "CANCELED")
        self.assertEqual(r["state"], self.ex.query("c1")["status"])
        self.assertEqual(D(OrderManager(self.ex, self.jp).j["c1"]["executedQty"]), D("0.4"))  # persisted
    # B
    def test_B_opening_plus_buy_minus_sell_reconciles(self):
        self._new("b1", "BUY", "1.0"); self.ex.fill("b1", D("1.0")); self.om.reconcile("b1")
        self._new("s1", "SELL", "0.3", "100"); self.ex.fill("s1", D("0.3")); self.om.reconcile("s1")
        res = self.om.balance_check(expected_btc=D("1.2"), opening_btc=D("0.5"))
        self.assertTrue(res["match"]); self.assertEqual(res["journal_btc"], D("1.2")); self.assertFalse(res["halted"])
    # C
    def test_C_mismatch_hard_stops_new_orders(self):
        self._new("b1"); self.ex.fill("b1", D("1.0")); self.om.reconcile("b1")
        self.ex.balances["BTC"] += D("0.00001")
        res = self.om.balance_check(opening_btc=D("0.5"))
        self.assertFalse(res["match"]); self.assertTrue(res["halted"])
        calls = self.ex.new_order_calls
        with self.assertRaises(RuntimeError): self.om.intent("x", "BTCUSDT", "BUY", D("1"), D("10"))
        self.om.j["pre"] = {"state": "INTENT", "symbol": "BTCUSDT", "side": "BUY", "qty": "1", "price": "10"}
        with self.assertRaises(RuntimeError): self.om.submit("pre")
        self.assertEqual(self.ex.new_order_calls, calls); self.assertEqual(self.om.escalations[-1]["to"], "Risk")
        with self.assertRaises(PermissionError): self.om.clear_halt("Execution Trader")
    def test_C2_expected_mismatch_also_halts(self):
        res = self.om.balance_check(expected_btc=D("0.6"), opening_btc=D("0.5"))
        self.assertFalse(res["match"]); self.assertTrue(self.om.halted)
    # D
    def test_D_timeout_then_2013_then_found_bounded_no_resubmit(self):
        self.ex.drop_ack = True; self.assertEqual(self._new("c1")["state"], "UNKNOWN")
        self.ex.hidden_until_query["c1"] = 1
        r = self.om.reconcile("c1")
        self.assertEqual(r["state"], "NEW"); self.assertEqual(r["query_attempts"], 2)
        self.assertEqual(self.ex.new_order_calls, 1); self.assertEqual(self.sleeps, [2.0])
    def test_D2_never_not_placed_before_bound(self):
        self.ex.drop_ack = True; self._new("c1"); self.ex.hidden_until_query["c1"] = 2
        r = self.om.reconcile("c1")
        self.assertEqual(r["state"], "NEW"); self.assertEqual(self.ex.query_calls, 3); self.assertEqual(self.ex.new_order_calls, 1)
    # E
    def test_E_exhausted_goes_unknown_hold_and_escalates(self):
        self.ex.fail_next = "timeout"; self._new("c1")
        r = self.om.reconcile("c1")
        self.assertEqual(r["state"], "UNKNOWN_HOLD"); self.assertEqual(r["escalated_to"], "Risk")
        self.assertEqual(self.ex.query_calls, 3); self.assertEqual(self.ex.new_order_calls, 1)
        self.assertEqual(self.om.escalations[-1]["to"], "Risk")
        self.om.recover(); self.om.submit("c1"); self.om.reconcile("c1")
        self.assertEqual(self.ex.new_order_calls, 1); self.assertEqual(self.ex.query_calls, 3)
        with self.assertRaises(PermissionError): self.om.risk_resolve_hold("c1", "Execution Trader")
        self.assertEqual(self.om.risk_resolve_hold("c1", "Risk Officer")["state"], "NOT_PLACED")
        self.om.submit("c1"); self.assertEqual(self.ex.new_order_calls, 1)  # no auto re-entry
    def test_E2_crash_mid_submit_recover_holds(self):
        self.om.intent("c1", "BTCUSDT", "BUY", D("1"), D("10")); self.om.j["c1"]["state"] = "SUBMITTING"; self.om._save()
        om2 = OrderManager(self.ex, self.jp); om2.recover()
        self.assertEqual(om2.j["c1"]["state"], "UNKNOWN_HOLD"); self.assertEqual(len(self.ex.orders), 0)
    # G
    def test_G_socket_blocked(self):
        with self.assertRaises(AssertionError): socket.create_connection(("example.com", 80))
if __name__ == "__main__": unittest.main(verbosity=2)
