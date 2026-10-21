import copy, os, tempfile, unittest
from decimal import Decimal as D
from paperbot.core import virtual_ledger_r3 as R3
from paperbot import risk
from tests.helpers import make_engine


def ledger():
    return R3.VirtualLedger(os.path.join(tempfile.mkdtemp(), "l.json"))


class TestRisk(unittest.TestCase):
    def test_risk_limits(self):   # pre-registered #8
        L = ledger()
        self.assertEqual(L.pretrade("BTCUSDT", 50000, 49500, "27.00")["notional"], D("27.00"))   # 1.0% stop, $27 cap
        with self.assertRaises(R3.RiskReject):
            L.pretrade("BTCUSDT", 50000, 49500, "27.01")
        self.assertEqual(L.pretrade("BTCUSDT", 50000, 49150, "20.00")["notional"], D("20.00"))   # 1.7% stop, $20
        with self.assertRaises(R3.RiskReject):
            L.pretrade("BTCUSDT", 50000, 49500, "19.99")
        with self.assertRaises(R3.RiskReject):
            L.pretrade("BTCUSDT", 50000, 49505, "20")       # 0.99% stop
        with self.assertRaises(R3.RiskReject):
            L.pretrade("BTCUSDT", 50000, 49145, "20")       # 1.71% stop
        ap = risk.approve(L, "BTCUSDT", 60000)
        self.assertEqual(ap["qty"], D("0.00036"))           # 21.73/60000 rounded DOWN
        self.assertLessEqual(ap["risk"], D("0.50"))
        L.register(ap, "c1")
        with self.assertRaises(R3.RiskReject) as c:
            risk.approve(L, "BTCUSDT", 60000)
        self.assertIn("max 1 open position", str(c.exception))
        old = R3.MAX_OPEN_POSITIONS
        R3.MAX_OPEN_POSITIONS = 2
        try:
            L.positions["BTCUSDT"]["risk"] = "0.40"
            with self.assertRaises(R3.RiskReject) as c:
                L.pretrade("ETHUSDT", 3000, 2955, "21")
            self.assertIn("aggregate", str(c.exception))
        finally:
            R3.MAX_OPEN_POSITIONS = old

    def test_risk_config_checksum_fail_closed(self):   # ADDED (Risk)
        self.assertEqual(risk.verify_risk_config(), risk.RISK_LIMITS_SHA256)
        self.assertEqual(risk.RISK_LIMITS, risk.r3_limits())
        for k, v in (("max_notional_cap", "30.00"), ("max_loss_per_position", "0.60"), ("max_open_positions", 2)):
            bad = copy.deepcopy(risk.RISK_LIMITS); bad[k] = v
            with self.assertRaises(risk.RiskConfigError):
                risk.verify_risk_config(bad)
            with self.assertRaises(risk.RiskConfigError):
                make_engine(risk_limits=bad)
        old = R3.MAX_NOTIONAL_CAP
        R3.MAX_NOTIONAL_CAP = D("30")          # tampered core constant also fails closed
        try:
            with self.assertRaises(risk.RiskConfigError):
                risk.verify_risk_config()
        finally:
            R3.MAX_NOTIONAL_CAP = old
