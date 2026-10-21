"""T-040 incident PRE_T013_CONDITIONS: reproduce original v2 defects. Must FAIL on T-039 lifecycle_v2, PASS on lifecycle_v3.
Select module with LIFECYCLE_MODULE=lifecycle_v2|lifecycle_v3 (PYTHONPATH points at the matching folder)."""
import importlib, os, tempfile, unittest, socket
from decimal import Decimal as D
L = importlib.import_module(os.environ.get("LIFECYCLE_MODULE", "lifecycle_v3"))
def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net
class Repro(unittest.TestCase):
    def setUp(self):
        self.jp = os.path.join(tempfile.mkdtemp(), "j.json")
        self.ex = L.MockExchange({"USDT": D("100"), "BTC": D("0.5")}); self.om = L.OrderManager(self.ex, self.jp)
        self.ex.balances["BTC"] += D("0.00001"); self.om.balance_check(opening_btc=D("0.5")); assert self.om.halted
    def test_R1_halt_survives_restart(self):
        om2 = L.OrderManager(self.ex, self.jp); self.assertTrue(om2.halted)
        with self.assertRaises(RuntimeError): om2.intent("x", "BTCUSDT", "BUY", D("1"), D("10"))
    def test_R2_reason_and_escalations_survive_restart(self):
        om2 = L.OrderManager(self.ex, self.jp)
        self.assertIn("BALANCE_MISMATCH", om2.halt_reason or ""); self.assertTrue(om2.escalations); self.assertEqual(om2.escalations[-1]["to"], "Risk")
    def test_R3_string_approver_cannot_clear(self):
        try: self.om.clear_halt("Risk Officer")
        except PermissionError: pass
        self.assertTrue(self.om.halted)
if __name__ == "__main__": unittest.main(verbosity=2)
