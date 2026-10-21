"""T-041 PRE_T013_CONDITIONS: duplicate submit for the same intent while its first order is UNKNOWN.
Must FAIL on T-040 lifecycle_v3, PASS on T-041 lifecycle_v4. LIFECYCLE_MODULE=lifecycle_v3|lifecycle_v4 (PYTHONPATH -> folder)."""
import importlib, os, tempfile, unittest, socket
from decimal import Decimal as D
L = importlib.import_module(os.environ.get("LIFECYCLE_MODULE", "lifecycle_v4"))
def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net
ARGS = ("BTCUSDT", "BUY", D("0.0003"), D("80000"))
class Repro(unittest.TestCase):
    def setUp(self):
        self.jp = os.path.join(tempfile.mkdtemp(), "j.json")
        self.ex = L.MockExchange(); self.om = L.OrderManager(self.ex, self.jp)
        self.ex.drop_ack = True                       # exchange accepts, ack lost -> UNKNOWN
        self.om.intent("a1", *ARGS); self.assertEqual(self.om.submit("a1")["state"], "UNKNOWN")
    def _retry(self, om, cid):
        try: om.intent(cid, *ARGS); om.submit(cid)
        except RuntimeError: pass                     # BLOCKED is the desired outcome
    def test_R1_new_client_id_same_intent_not_sent(self):
        self._retry(self.om, "a2")
        self.assertEqual(self.ex.new_order_calls, 1); self.assertEqual(len(self.ex.orders), 1)
    def test_R2_lock_survives_restart(self):
        om2 = L.OrderManager(self.ex, self.jp); self._retry(om2, "a3")
        self.assertEqual(self.ex.new_order_calls, 1); self.assertEqual(len(self.ex.orders), 1)
    def test_R3_lock_survives_unknown_hold(self):
        self.ex.hidden_until_query["a1"] = 99
        self.assertEqual(self.om.reconcile("a1")["state"], "UNKNOWN_HOLD")
        self._retry(self.om, "a4"); self.assertEqual(self.ex.new_order_calls, 1)
if __name__ == "__main__": unittest.main(verbosity=2)
