"""Per-case failing-first for verify_risk_config Futures limits (Validator): each loose value must be rejected
for ITS OWN limit (error message names the field). Calls fall back to verify_risk_config() when the function has
no futures_config parameter (pre-fix code), so pre-fix runs fail on assertions, not on TypeError."""
import hashlib, inspect, json, os, shutil, tempfile, unittest
from paperbot import risk

FUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "futures", "risk_config.json")


def call(**kw):
    params = inspect.signature(risk.verify_risk_config).parameters
    return risk.verify_risk_config(**{k: v for k, v in kw.items() if k in params})


class PerCase(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def loose(self, field, **upd):
        c = json.load(open(FUT)); c.update(upd); raw = json.dumps(c).encode()
        p = os.path.join(self.d, "rc.json"); open(p, "wb").write(raw)
        open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
        with self.assertRaisesRegex(risk.RiskConfigError, r"\b%s\b" % field):
            call(futures_config=p)

    def test_P1_notional_27(self):
        self.loose("max_notional_usd", max_notional_usd=27)

    def test_P2_notional_2561(self):
        self.loose("max_notional_usd", max_notional_usd=25.61)

    def test_P3_stop_17(self):
        self.loose("stop_max_pct", stop_max_pct=1.7)

    def test_P4_stop_09(self):
        self.loose("stop_min_pct", stop_min_pct=0.9)

    def test_P5_loss_051(self):
        self.loose("max_loss_usd", max_loss_usd=0.51)

    def test_P6_leverage_2(self):
        self.loose("max_leverage", max_leverage=2)

    def test_P7_min_notional_19(self):
        self.loose("min_notional_usd", min_notional_usd=19)

    def test_P8_symbol_btc_rejected(self):
        with self.assertRaisesRegex(risk.RiskConfigError, r"\bsymbol"):
            call(symbols=["BTCUSDT"])

    def test_P9_symbol_eth_plus_btc_rejected(self):
        with self.assertRaisesRegex(risk.RiskConfigError, r"\bsymbol"):
            call(symbols=["ETHUSDT", "BTCUSDT"])

    def test_P10_symbol_eth_ok(self):
        self.assertEqual(call(symbols=["ETHUSDT"]), risk.RISK_LIMITS_SHA256)
        self.assertTrue("symbols" in inspect.signature(risk.verify_risk_config).parameters, "no symbol check")


if __name__ == "__main__":
    unittest.main()
