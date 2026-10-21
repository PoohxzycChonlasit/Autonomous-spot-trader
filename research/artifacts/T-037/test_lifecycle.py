import os, tempfile, unittest, socket
from decimal import Decimal as D
from lifecycle import MockExchange, OrderManager, NetworkTimeout

def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.jp = os.path.join(self.d, "j.json")
        self.ex = MockExchange(); self.om = OrderManager(self.ex, self.jp)
    def _new(self, cid="c1", qty="0.0001", px="60000"):
        self.om.intent(cid, "BTCUSDT", "BUY", D(qty), D(px)); return self.om.submit(cid)
    def test_01_intent_persisted_before_submit(self):
        self.om.intent("c1", "BTCUSDT", "BUY", D("0.0001"), D("60000"))
        self.assertEqual(OrderManager(self.ex, self.jp).j["c1"]["state"], "INTENT")
        self.assertEqual(self.ex.orders, {})
    def test_02_ack(self):
        self.assertEqual(self._new()["state"], "NEW")
    def test_03_partial_fill(self):
        self._new(); self.ex.fill("c1", D("0.00004"))
        self.assertEqual(self.om.reconcile("c1")["state"], "PARTIALLY_FILLED")
    def test_04_full_fill(self):
        self._new(); self.ex.fill("c1", D("0.0001"))
        self.assertEqual(self.om.reconcile("c1")["state"], "FILLED")
    def test_05_cancel_and_cancel_after_fill(self):
        self._new(); self.assertEqual(self.om.cancel("c1")["state"], "CANCELED")
        self._new("c2"); self.ex.fill("c2", D("0.0001"))
        self.assertEqual(self.om.cancel("c2")["state"], "FILLED")
    def test_06_duplicate_client_id_no_second_order(self):
        self._new(); self.om.intent("c1", "BTCUSDT", "BUY", D("1"), D("1"))
        self.om.submit("c1"); self.assertEqual(len(self.ex.orders), 1)
        self.om.j["c1"]["state"] = "INTENT"; self.om.submit("c1")   # forced replay
        self.assertEqual(len(self.ex.orders), 1); self.assertEqual(self.om.j["c1"]["state"], "UNKNOWN")
    def test_07_unknown_status_lost_ack_reconciled_not_resubmitted(self):
        self.ex.drop_ack = True; r = self._new()
        self.assertEqual(r["state"], "UNKNOWN"); self.assertEqual(len(self.ex.orders), 1)
        self.om.submit("c1"); self.assertEqual(len(self.ex.orders), 1)
        self.assertEqual(self.om.reconcile("c1")["state"], "NEW")
    def test_07b_timeout_before_accept_marks_not_placed(self):
        self.ex.fail_next = "timeout"; self.assertEqual(self._new()["state"], "UNKNOWN")
        self.assertEqual(self.om.reconcile("c1")["state"], "NOT_PLACED")
        self.assertEqual(len(self.ex.orders), 0)
    def test_08_restart_recovery_no_blind_resubmit(self):
        self.om.intent("c1", "BTCUSDT", "BUY", D("0.0001"), D("60000"))
        self.om.j["c1"]["state"] = "SUBMITTING"; self.om._save()       # crash mid-submit
        om2 = OrderManager(self.ex, self.jp); om2.recover()
        self.assertEqual(om2.j["c1"]["state"], "NOT_PLACED"); self.assertEqual(len(self.ex.orders), 0)
        self.ex.drop_ack = True; self._new("c2"); self.ex.fill("c2", D("0.0001"))
        om3 = OrderManager(self.ex, self.jp); om3.recover()
        self.assertEqual(om3.j["c2"]["state"], "FILLED"); self.assertEqual(len(self.ex.orders), 1)
    def test_09_balance_position_reconciliation(self):
        self._new(); self.ex.fill("c1", D("0.0001"))
        self.om.reconcile("c1"); self.assertTrue(self.om.balance_check(D("0.0001"))["match"])
        self.ex.balances["BTC"] += D("0.00001")                          # external drift
        self.assertFalse(self.om.balance_check(D("0.0001"))["match"])
    def test_10_exchange_errors(self):
        self.om.intent("c1", "BTCUSDT", "BUY", D("0.00001"), D("60000"))
        self.assertEqual(self.om.submit("c1")["state"], "REJECTED")       # min notional
        self.ex.fail_next = (-1003, "Too many requests"); r = self._new("c2")
        self.assertEqual(r["state"], "REJECTED"); self.assertEqual(r["error"], -1003)
    def test_11_safe_shutdown(self):
        self._new("c1"); self._new("c2"); self.ex.fill("c2", D("0.00004")); self.om.reconcile("c2")
        j = self.om.shutdown(); self.assertTrue(all(r["state"] == "CANCELED" for r in j.values()))
        with self.assertRaises(RuntimeError): self.om.intent("c3", "BTCUSDT", "BUY", D("1"), D("1"))
if __name__ == "__main__": unittest.main(verbosity=2)
