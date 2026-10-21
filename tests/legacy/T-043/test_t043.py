"""T-043 LEDGER_PARTIAL_FILL_LOSS repro + guards. LEDGER_MODULE=virtual_ledger_r2|virtual_ledger_r3 (PYTHONPATH -> folder).
Must FAIL on T-041 r2 (C1-C3, C5) and PASS on r3."""
import importlib, os, tempfile, unittest, socket
from decimal import Decimal as D
VL = importlib.import_module(os.environ.get("LEDGER_MODULE", "virtual_ledger_r3"))
def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net

class PartialExit(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "ledger.json"); self.v = VL.VirtualLedger(self.p)
        a = self.v.pretrade("ETHUSDT", 3000, 2970, 27)        # $27 at 1% stop
        self.assertEqual(a["qty"], D("0.0090")); self.v.register(a, "E1")
        self.v.apply_fill("E1", "ETHUSDT", "BUY", a["qty"], D("3000"))
    def _sells(self, legs):
        out = []
        for i, (q, px) in enumerate(legs):
            before = self.v.realized; self.v.apply_fill("X%d" % i, "ETHUSDT", "SELL", D(q), D(px)); out.append(self.v.realized - before)
        return out
    def test_C1_two_half_sells_at_2940_halt(self):
        legs = self._sells([("0.0045", "2940"), ("0.0045", "2940")])
        for x in legs: self.assertGreater(x, D("-0.50"))        # each fill alone is within limit
        self.assertLess(sum(legs), D("-0.50")); self.assertAlmostEqual(float(sum(legs)), -0.620, places=3)
        self.assertTrue(self.v.halted); self.assertEqual(len(self.v.breaches), 1)
    def test_C2_risk_scenario_two_halves_0593_excl_fees(self):
        legs = self._sells([("0.0045", "2934.12"), ("0.0045", "2934.12")])  # price loss 0.296 each, 0.593 total
        self.assertAlmostEqual(float(D("0.0090") * (3000 - D("2934.12"))), 0.593, places=3)
        self.assertTrue(self.v.halted); self.assertIn("cumulative", self.v.halt_reason)
    def test_C3_three_sells_halt_on_third(self):
        self._sells([("0.0030", "2950"), ("0.0030", "2945")]); self.assertFalse(self.v.halted)   # cum ~ -0.37
        self._sells([("0.0030", "2940")]); self.assertTrue(self.v.halted)                        # cum ~ -0.58
        self.assertEqual(self.v.breaches[0]["entry_cid"], "E1")
    def test_C4_cumulative_within_limit_no_halt(self):
        legs = self._sells([("0.0030", "2975"), ("0.0030", "2972"), ("0.0030", "2970")])
        self.assertGreaterEqual(sum(legs), D("-0.50")); self.assertFalse(self.v.halted); self.assertEqual(self.v.breaches, [])
        self.v.pretrade("ETHUSDT", 3000, 2970, 25)              # can trade again
    def test_C5_halt_survives_restart(self):
        self._sells([("0.0045", "2940"), ("0.0045", "2940")])
        v2 = VL.VirtualLedger(self.p); self.assertTrue(v2.halted); self.assertEqual(len(v2.breaches), 1)
        with self.assertRaises(VL.LedgerHalted): v2.pretrade("BTCUSDT", 100000, 99000, 25)
    def test_C6_cum_persists_across_restart_mid_position(self):
        self._sells([("0.0045", "2940")]); self.assertFalse(self.v.halted)
        v2 = VL.VirtualLedger(self.p); v2.apply_fill("X9", "ETHUSDT", "SELL", D("0.0045"), D("2940")); self.assertTrue(v2.halted)
    def test_C7_bounds_not_relaxed(self):
        self.assertEqual(VL.MAX_RISK_PER_TRADE, D("0.50")); self.assertEqual(VL.MAX_NOTIONAL_CAP, D("27.00")); self.assertEqual(VL.MIN_NOTIONAL_BAR, D("20"))
        self.assertEqual((VL.MIN_STOP_PCT, VL.MAX_STOP_PCT), (D("0.01"), D("0.017"))); self.assertEqual(VL.AGG_RISK_CAP, D("0.66"))
        self.assertEqual(VL.MAX_OPEN_POSITIONS, 1); self.assertEqual((VL.SIZING_FEES_RT, VL.SIZING_SLIPPAGE), (D("0.0060"), D("0.002")))
if __name__ == "__main__": unittest.main(verbosity=2)
