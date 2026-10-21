"""verify_risk_config() checks the binding Futures limits (futures/risk_config.json, sha-locked): notional <= 25.6,
fixed stop 1.0%, $0.50/trade, leverage 1, single ETH position. Never looser. r3 constant integrity check kept."""
import hashlib, inspect, json, os, shutil, tempfile, unittest
from paperbot import risk

FUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "futures", "risk_config.json")


class TestFuturesLimits(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        if "futures_config" not in inspect.signature(risk.verify_risk_config).parameters:
            self.fail("verify_risk_config has no futures_config check")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def copy(self, bad_sha=False, **upd):
        c = json.load(open(FUT)); c.update(upd); raw = json.dumps(c).encode()
        p = os.path.join(self.d, "rc%d.json" % len(os.listdir(self.d)))
        open(p, "wb").write(raw); open(p + ".sha256", "w").write("0" * 64 if bad_sha else hashlib.sha256(raw).hexdigest())
        return p

    def test_shipped_passes(self):
        self.assertEqual(risk.verify_risk_config(), risk.RISK_LIMITS_SHA256)
        self.assertEqual(risk.verify_risk_config(futures_config=FUT), risk.RISK_LIMITS_SHA256)

    def test_rejects_looser_or_invalid(self):
        for upd in ({"max_notional_usd": 27}, {"max_notional_usd": 25.61}, {"stop_max_pct": 1.7}, {"stop_min_pct": 0.9},
                    {"stop_min_pct": 1.7, "stop_max_pct": 1.7}, {"max_loss_usd": 0.51}, {"max_leverage": 2},
                    {"min_notional_usd": 19}):
            with self.assertRaises(risk.RiskConfigError, msg=upd):
                risk.verify_risk_config(futures_config=self.copy(**upd))

    def test_rejects_27_and_17_explicitly(self):
        with self.assertRaises(risk.RiskConfigError):
            risk.verify_risk_config(futures_config=self.copy(max_notional_usd=27, stop_max_pct=1.7))

    def test_sha_mismatch_and_missing(self):
        with self.assertRaises(risk.RiskConfigError):
            risk.verify_risk_config(futures_config=self.copy(bad_sha=True))
        with self.assertRaises(risk.RiskConfigError):
            risk.verify_risk_config(futures_config=os.path.join(self.d, "nope.json"))

    def test_single_position(self):
        bad = dict(risk.RISK_LIMITS, max_open_positions=2)
        with self.assertRaises(risk.RiskConfigError):
            risk.verify_risk_config(bad, futures_config=FUT)
        self.assertEqual(risk.FUTURES_BOUNDS["max_open_positions"], 1)

    def test_stricter_is_allowed(self):
        self.assertEqual(risk.verify_risk_config(futures_config=self.copy(max_notional_usd=22, max_loss_usd=0.4)),
                         risk.RISK_LIMITS_SHA256)


if __name__ == "__main__":
    unittest.main()
