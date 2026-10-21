"""T-051 futures simulator tests. Expected values are hand-calculated in comments/literals."""
import hashlib, json, os, re, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FUT = os.path.join(ROOT, "futures")
DAY0 = 1_790_000_000 - (1_790_000_000 % 86400)  # a UTC midnight

BASE_CFG = {"max_leverage": 1, "max_loss_usd": 0.50, "stress_rt_pct": 0.80, "gap_allowance_pct": 0.50,
            "funding_allowance_pct": 0.05, "stale_after_s": 60, "max_hold_s": 3600,
            "min_notional_usd": 0, "max_notional_usd": 1e9, "stop_min_pct": 0, "stop_max_pct": 100,
            "mmr_UNVERIFIED": 0.004, "allowed_regime": "NORMAL"}
# Test-only SYNTHETIC fixture (status VERIFIED is synthetic, not a real exchange confirmation).
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_synthetic_VERIFIED.json")) as _f:
    FIX = json.load(_f)


class Clock:
    def __init__(self, t): self.t = t
    def now(self): return self.t


def write_cfg(d, cfg=None, bad_sum=False):
    p = os.path.join(d, "risk_config.json")
    with open(p, "w") as f:
        json.dump(cfg or BASE_CFG, f)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    with open(p + ".sha256", "w") as f:
        f.write(("0" * 64 if bad_sum else h) + "\n")
    return p


def write_fix(d, fix=None):
    p = os.path.join(d, "fixture.json")
    with open(p, "w") as f:
        json.dump(fix or FIX, f)
    return p


def make(d=None, cfg=None, fix=None, equity=100.0, bad_sum=False, t=DAY0 + 3600):
    from futures.sim import FuturesSim
    d = d or tempfile.mkdtemp(prefix="t051-")
    c = Clock(t)
    s = FuturesSim(c, os.path.join(d, "j.sqlite"), equity, write_cfg(d, cfg, bad_sum), write_fix(d, fix))
    return s, c, d


def reopen(d, c, equity=100.0):
    from futures.sim import FuturesSim
    return FuturesSim(c, os.path.join(d, "j.sqlite"), equity, os.path.join(d, "risk_config.json"),
                      os.path.join(d, "fixture.json"))


class T(unittest.TestCase):
    def opened(self, side="LONG", qty=1.0, px=10.0, stop=None, cid="e1", s=None):
        s, c, d = s or make()
        s.on_mark("TESTUSDT", px)
        stop = stop if stop is not None else (9.95 if side == "LONG" else 10.05)
        r = s.open(cid, "TESTUSDT", side, qty, px, stop)
        self.assertTrue(r["ok"], r)
        return s, c, d

    # 1 intraday P&L, mark-based unrealized, fill-based realized
    def test_01_long_profit(self):
        s, c, d = self.opened("LONG")
        s.on_mark("TESTUSDT", 10.20)
        self.assertAlmostEqual(s.unrealized(), 0.20, 9)          # 1*(10.20-10)
        s.exit_fill("x1", 1.0, 10.20)
        self.assertAlmostEqual(s.realized_net(), 0.1899, 9)      # 0.20 - (0.005 + 0.0051)

    def test_01_long_loss(self):
        s, c, d = self.opened("LONG")
        s.on_mark("TESTUSDT", 9.97)
        self.assertAlmostEqual(s.unrealized(), -0.03, 9)
        s.exit_fill("x1", 1.0, 9.97)
        self.assertAlmostEqual(s.realized_net(), -0.039985, 9)   # -0.03 - (0.005 + 0.004985)

    def test_01_short_profit(self):
        s, c, d = self.opened("SHORT")
        s.on_mark("TESTUSDT", 9.80)
        self.assertAlmostEqual(s.unrealized(), 0.20, 9)          # 1*(10-9.80)
        s.exit_fill("x1", 1.0, 9.80)
        self.assertAlmostEqual(s.realized_net(), 0.1901, 9)      # 0.20 - (0.005 + 0.0049)

    def test_01_short_loss(self):
        s, c, d = self.opened("SHORT")
        s.on_mark("TESTUSDT", 10.03)
        self.assertAlmostEqual(s.unrealized(), -0.03, 9)
        s.exit_fill("x1", 1.0, 10.03)
        self.assertAlmostEqual(s.realized_net(), -0.040015, 9)   # -0.03 - (0.005 + 0.005015)

    def test_01_unrealized_uses_mark_not_fill(self):
        s, c, d = self.opened("LONG")
        s.on_mark("TESTUSDT", 10.10)
        self.assertAlmostEqual(s.unrealized(), 0.10, 9)
        s.exit_fill("x1", 1.0, 10.05)                            # fill differs from mark
        self.assertAlmostEqual(s.realized_net(), 0.05 - 0.005 - 0.005025, 9)

    # 2 holding duration + time exit
    def test_02_max_hold_exit(self):
        s, c, d = self.opened("LONG")
        c.t += 3599; s.on_mark("TESTUSDT", 10.01); s.tick()
        self.assertIsNotNone(s.position)
        self.assertEqual(s.holding_s(), 3599)
        c.t += 1; s.on_mark("TESTUSDT", 10.01); s.tick()
        self.assertIsNone(s.position)
        self.assertEqual(s.closed[-1]["exit_reason"], "max_hold")
        self.assertEqual(s.closed[-1]["held_s"], 3600)
        self.assertAlmostEqual(s.realized_net(), 0.01 - 0.005 - 0.005005, 9)

    # 3 partial fills near deadline
    def test_03_partial_then_deadline_close(self):
        s, c, d = self.opened("LONG", qty=1.0)
        c.t += 3500; s.on_mark("TESTUSDT", 9.98)
        r = s.exit_fill("x1", 0.4, 9.98)                         # partial: 0.6 remaining
        self.assertTrue(r["ok"]); self.assertAlmostEqual(s.position["qty"], 0.6, 9)
        c.t += 100; s.on_mark("TESTUSDT", 9.97); s.tick()        # deadline -> remainder reduce-only
        self.assertIsNone(s.position)
        t = s.closed[-1]
        self.assertEqual(t["entry_cid"], "e1"); self.assertEqual(t["fills"], 3)
        # gross: 0.4*-0.02 + 0.6*-0.03 = -0.026; fees: 0.005 + 0.4*9.98*.0005 + 0.6*9.97*.0005 = 0.005+0.001996+0.002991
        self.assertAlmostEqual(t["net"], -0.026 - 0.009987, 9)
        self.assertLessEqual(-t["net"], 0.50)

    # 4 funding + fees from notional
    def test_04_funding_positive_rate(self):
        L, _, _ = self.opened("LONG"); S, _, _ = self.opened("SHORT")
        for s in (L, S):
            s.on_mark("TESTUSDT", 10.0); s.apply_funding(0.0001)  # q*mark*rate = 0.001
        self.assertAlmostEqual(L.position["funding"], -0.001, 12)
        self.assertAlmostEqual(S.position["funding"], 0.001, 12)

    def test_04_funding_negative_rate(self):
        L, _, _ = self.opened("LONG"); S, _, _ = self.opened("SHORT")
        for s in (L, S):
            s.on_mark("TESTUSDT", 10.0); s.apply_funding(-0.0002)  # 0.002
        self.assertAlmostEqual(L.position["funding"], 0.002, 12)
        self.assertAlmostEqual(S.position["funding"], -0.002, 12)

    def test_04_fee_from_fill_notional_not_balance(self):
        s, c, d = make(equity=1000.0)
        s.on_mark("TESTUSDT", 10.0); s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)
        self.assertAlmostEqual(s.position["fees"], 0.005, 12)      # 0.0005*10, not 0.0005*1000

    # 5 restart
    def test_05_restart_recovers_and_halt_persists(self):
        s, c, d = self.opened("LONG")
        s.on_http_status(429)
        self.assertTrue(s.halted)
        s2 = reopen(d, c)
        self.assertTrue(s2.halted)
        self.assertEqual(s2.position["entry_cid"], "e1"); self.assertAlmostEqual(s2.position["qty"], 1.0)
        s2.on_mark("TESTUSDT", 10.0)
        self.assertFalse(s2.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["ok"])

    def test_05_restart_no_duplicate_order(self):
        s, c, d = self.opened("LONG")
        s2 = reopen(d, c); s2.on_mark("TESTUSDT", 10.0)
        r = s2.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "duplicate_cid")
        r = s2.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "position_open")

    # 6 daily report UTC
    def test_06_daily_report(self):
        s, c, d = self.opened("LONG")                              # day0 01:00 UTC
        s.on_mark("TESTUSDT", 10.0); s.apply_funding(0.0001)       # -0.001
        s.on_mark("TESTUSDT", 9.97); s.tick()                      # trough eq
        s.exit_fill("x1", 1.0, 10.10)                              # realized gross 0.10
        c.t = DAY0 + 86400 + 60                                    # next UTC day
        s.on_mark("TESTUSDT", 10.0); s.open("e2", "TESTUSDT", "SHORT", 1.0, 10.0, 10.05)
        s.on_mark("TESTUSDT", 9.90)
        r0 = s.daily_report(DAY0)
        self.assertAlmostEqual(r0["realized"], 0.10, 9)
        self.assertAlmostEqual(r0["fees"], 0.005 + 0.00505, 9)
        self.assertAlmostEqual(r0["funding"], -0.001, 9)
        self.assertAlmostEqual(r0["unrealized"], 0.0, 9)
        # equity path (net incl fees/funding, mark-based): after open -0.005; funding -0.006; mark 9.97: -0.036 -> dd 0.031
        self.assertAlmostEqual(r0["drawdown"], 0.031, 9)
        r1 = s.daily_report(DAY0 + 86400)
        self.assertAlmostEqual(r1["unrealized"], 0.10, 9)
        self.assertAlmostEqual(r1["fees"], 0.005, 9)
        self.assertAlmostEqual(r1["realized"], 0.0, 9)

    # 7 margin stress
    def test_07_liquidation_before_stop_rejected(self):
        # SHORT 1x: LP = 2*10/(1.004) = 19.9203; stop 20 is beyond LP -> reject (cap widened to isolate)
        cfg = dict(BASE_CFG, max_loss_usd=100.0)
        s, c, d = make(cfg=cfg)
        s.on_mark("TESTUSDT", 10.0)
        r = s.open("e1", "TESTUSDT", "SHORT", 1.0, 10.0, 20.0)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "liquidation_before_stop")
        # with liquidation fee: SHORT LP = 2*10/(1+0.004+0.0125) = 20/1.0165
        self.assertAlmostEqual(s.liq_price("TESTUSDT", "SHORT", 10.0), 20.0 / 1.0165, 9)
        self.assertEqual(s.liq_price("TESTUSDT", "LONG", 10.0), 0.0)

    def test_07_short_gap_through_stop_halts(self):
        s, c, d = self.opened("SHORT")                             # stop 10.05
        s.on_mark("TESTUSDT", 10.60); s.tick()                     # gap: exit at 10.60
        self.assertIsNone(s.position)
        # net = -0.60 - (0.005 + 0.0053) = -0.6103 > cap
        self.assertAlmostEqual(s.closed[-1]["net"], -0.6103, 9)
        self.assertTrue(s.halted); self.assertIn("loss_cap_breach", s.halt_reasons())

    def test_07_stop_within_cap_no_halt(self):
        s, c, d = self.opened("SHORT")
        s.on_mark("TESTUSDT", 10.06); s.tick()
        self.assertEqual(s.closed[-1]["exit_reason"], "stop"); self.assertFalse(s.halted)

    # 8 Risk's limits, one test each
    def test_08_L1_leverage(self):
        s, c, d = make(cfg=dict(BASE_CFG, max_leverage=2))
        self.assertTrue(s.halted); self.assertIn("config_invalid", s.halt_reasons())

    def test_08_L2_notional_le_equity(self):
        s, c, d = make(equity=9.0, cfg=dict(BASE_CFG, max_loss_usd=100.0)); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "notional_gt_equity")

    def test_08_L3_max_loss(self):
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        # 1*0.30 + 10*(0.005+0.008+0.0005)=0.135 -> 0.435 ok ; stop 9.60: 0.40+0.135=0.535 reject
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.60)["reason"], "worst_case_gt_cap")
        self.assertTrue(s.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 9.70)["ok"])

    def test_08_L3_live_mark_cap_forces_exit(self):
        # stop far (9.70) but mark-based loss incl funding hits cap: open fee .005, funding rate .03 at 10 -> -0.30
        s, c, d = self.opened("LONG", stop=9.70)
        s.on_mark("TESTUSDT", 10.0); s.apply_funding(0.03)
        s.on_mark("TESTUSDT", 9.81); s.tick()
        # mark loss: 0.19 + 0.005 + 0.30 + est exit fee 0.004905 = 0.499905 < 0.5 -> still open
        self.assertIsNotNone(s.position)
        s.on_mark("TESTUSDT", 9.80); s.tick()                      # 0.20+0.005+0.30+0.0049 = 0.5099 >= 0.5
        self.assertIsNone(s.position); self.assertEqual(s.closed[-1]["exit_reason"], "loss_cap")

    def test_08_L4_stop_mandatory(self):
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, None)["reason"], "stop_required")
        self.assertEqual(s.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 10.05)["reason"], "stop_wrong_side")

    def test_08_L5_reduce_only(self):
        s, c, d = self.opened("LONG")
        self.assertEqual(s.exit_fill("x1", 1.1, 10.0)["reason"], "reduce_only_violation")

    def test_08_L6_no_adding_no_martingale(self):
        s, c, d = self.opened("LONG")
        self.assertEqual(s.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "position_open")
        s.exit_fill("x1", 1.0, 9.97)                               # loss, notional 10
        s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e3", "TESTUSDT", "LONG", 1.5, 10.0, 9.97)["reason"], "martingale")
        self.assertTrue(s.open("e4", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["ok"])

    def test_08_L7_stress_cost(self):
        # stress 0.80% on notional 10 = 0.08 is part of worst case: stop 9.64 -> 0.36+0.135=0.495 ok
        s, c, d = make(cfg=dict(BASE_CFG, stress_rt_pct=0.90)); s.on_mark("TESTUSDT", 10.0)
        # with 0.90%: 0.36 + 10*(0.005+0.009+0.0005)=0.505 reject
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.64)["reason"], "worst_case_gt_cap")
        s2, _, _ = make(); s2.on_mark("TESTUSDT", 10.0)
        self.assertTrue(s2.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.64)["ok"])

    def test_08_L8_halt_unknown_order_state(self):
        s, c, d = self.opened("LONG")
        s.on_order_update("e1", "WEIRD")
        self.assertTrue(s.halted); self.assertIn("unknown_order_state", s.halt_reasons())

    def test_08_L8_halt_unknown_cid(self):
        s, c, d = make()
        s.on_order_update("nope", "FILLED")
        self.assertTrue(s.halted)

    def test_08_L8_halt_stale_data(self):
        s, c, d = self.opened("LONG")
        c.t += 61; s.tick()
        self.assertTrue(s.halted); self.assertIn("stale_data", s.halt_reasons())

    def test_08_L8_halt_missing_data(self):
        s, c, d = make()
        r = s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)
        self.assertFalse(r["ok"]); self.assertTrue(s.halted); self.assertIn("missing_data", s.halt_reasons())

    def test_08_L8_halt_418(self):
        s, c, d = make(); s.on_http_status(418)
        self.assertTrue(s.halted); self.assertIn("http_418", s.halt_reasons())

    # 9
    def test_09_leverage_param_rejected(self):
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95, leverage=2)["reason"], "leverage_gt_1")

    def test_09_notional_gt_equity(self):
        s, c, d = make(equity=50.0, cfg=dict(BASE_CFG, max_loss_usd=100.0)); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 5.1, 10.0, 9.95)["reason"], "notional_gt_equity")

    # 10
    def test_10_reduce_only_cannot_flip(self):
        s, c, d = self.opened("SHORT")
        self.assertEqual(s.exit_fill("x1", 2.0, 10.0)["reason"], "reduce_only_violation")
        self.assertEqual(s.position["side"], "SHORT"); self.assertAlmostEqual(s.position["qty"], 1.0)
        self.assertEqual(s.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "position_open")

    def test_10_exit_without_position(self):
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.exit_fill("x1", 1.0, 10.0)["reason"], "reduce_only_violation")

    # 11
    def test_11_checksum_mismatch_halts(self):
        s, c, d = make(bad_sum=True)
        self.assertTrue(s.halted); self.assertIn("config_checksum_mismatch", s.halt_reasons())
        s.on_mark("TESTUSDT", 10.0)
        self.assertFalse(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["ok"])

    def test_11_shipped_config_checksum_ok(self):
        from futures.sim import FuturesSim
        d = tempfile.mkdtemp()
        s = FuturesSim(Clock(DAY0), os.path.join(d, "j.sqlite"), 100.0, os.path.join(FUT, "risk_config.json"),
                       os.path.join(FUT, "exchange_fixture.json"))
        self.assertFalse(s.halted, s.halt_reasons())

    # 12
    def test_12_shipped_fixture_unverified_refuses(self):
        from futures.sim import FuturesSim
        d = tempfile.mkdtemp(); c = Clock(DAY0)
        s = FuturesSim(c, os.path.join(d, "j.sqlite"), 100.0, os.path.join(FUT, "risk_config.json"),
                       os.path.join(FUT, "exchange_fixture.json"))
        s.on_mark("ETHUSDT", 2000.0)
        # ETH: every used field VERIFIED except step_size -> still refused
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1990.0)["reason"], "fixture_unverified:step_size")
        s.on_mark("BTCUSDT", 60000.0)
        # BTC: MMR now VERIFIED (R1b); only step_size remains -> still refused
        self.assertEqual(s.open("e2", "BTCUSDT", "LONG", 0.001, 60000.0, 59900.0)["reason"], "fixture_unverified:step_size")

    def test_12_shipped_fixture_per_field_status(self):
        fx = json.load(open(os.path.join(FUT, "exchange_fixture.json")))
        self.assertTrue(fx["source"] and fx["timestamp"])
        exp = {"BTCUSDT": dict(taker_fee=(0.0005, "VERIFIED"), maker_fee=(0.0002, "VERIFIED"),
                               min_qty=("0.001", "VERIFIED"), tick_size=("0.10", "VERIFIED"),
                               liquidation_fee=(0.0125, "VERIFIED"), min_notional=(50, "VERIFIED"),
                               step_size=(None, "UNVERIFIED"), maintenance_margin_rate=(0.004, "VERIFIED")),
               "ETHUSDT": dict(taker_fee=(0.0005, "VERIFIED"), maker_fee=(0.0002, "VERIFIED"),
                               min_qty=("0.001", "VERIFIED"), tick_size=("0.01", "VERIFIED"),
                               liquidation_fee=(0.0125, "VERIFIED"), min_notional=(20, "VERIFIED"),
                               step_size=(None, "UNVERIFIED"), maintenance_margin_rate=(0.004, "VERIFIED"))}
        for sym, fields in exp.items():
            for k, (v, st) in fields.items():
                self.assertEqual(fx["symbols"][sym][k], {"value": v, "status": st}, (sym, k))

    def test_12_each_used_field_must_be_verified(self):
        from futures.sim import USED_FIELDS
        self.assertEqual(set(USED_FIELDS), {"min_notional", "step_size", "min_qty", "tick_size", "taker_fee",
                                            "liquidation_fee", "maintenance_margin_rate"})
        for field in USED_FIELDS:
            for st in ("PENDING", "UNVERIFIED", "UNKNOWN", "PENDING_VALIDATOR", "verified", "", None):
                fix = json.loads(json.dumps(FIX)); fix["symbols"]["TESTUSDT"][field]["status"] = st
                s, c, d = make(fix=fix); s.on_mark("TESTUSDT", 10.0)
                self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"],
                                 "fixture_unverified:" + field, (field, st))
            fix = json.loads(json.dumps(FIX)); del fix["symbols"]["TESTUSDT"][field]["status"]
            s, c, d = make(fix=fix); s.on_mark("TESTUSDT", 10.0)
            self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "fixture_unverified:" + field)

    def test_12_only_step_size_unverified_in_shipped(self):
        fx = json.load(open(os.path.join(FUT, "exchange_fixture.json")))
        for sym, fields in fx["symbols"].items():
            bad = sorted(k for k, e in fields.items() if e["status"] != "VERIFIED")
            self.assertEqual(bad, ["step_size"], sym)

    def test_12_verified_but_null_value_refuses(self):
        fix = json.loads(json.dumps(FIX)); fix["symbols"]["TESTUSDT"]["step_size"]["value"] = None
        s, c, d = make(fix=fix); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "fixture_missing_step_size")

    def test_12_min_qty_and_tick(self):
        fix = json.loads(json.dumps(FIX)); fix["symbols"]["TESTUSDT"]["min_qty"]["value"] = "1.0"
        s, c, d = make(fix=fix); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 0.6, 10.0, 9.95)["reason"], "below_min_qty")
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.955)["reason"], "off_tick")

    def test_12_missing_min_notional_refuses(self):
        fix = json.loads(json.dumps(FIX)); del fix["symbols"]["TESTUSDT"]["min_notional"]
        s, c, d = make(fix=fix); s.on_mark("TESTUSDT", 10.0)
        self.assertEqual(s.open("e1", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "fixture_unverified:min_notional")

    def test_12_unknown_symbol_refuses(self):
        s, c, d = make(); s.on_mark("XUSDT", 10.0)
        self.assertEqual(s.open("e1", "XUSDT", "LONG", 1.0, 10.0, 9.95)["reason"], "fixture_missing_symbol")

    # 13
    def test_13_duplicate_cid(self):
        s, c, d = self.opened("LONG")
        s.exit_fill("x1", 0.5, 10.0)
        self.assertEqual(s.exit_fill("x1", 0.5, 10.0)["reason"], "duplicate_cid")
        self.assertEqual(s.exit_fill("e1", 0.5, 10.0)["reason"], "duplicate_cid")

    # 14
    def test_14_regime_transition_halts(self):
        s, c, d = self.opened("LONG")
        s.on_regime("NORMAL"); self.assertFalse(s.halted)
        s.on_regime("HIGH_VOL")
        self.assertTrue(s.halted); self.assertIn("regime_transition", s.halt_reasons())

    def test_14_bad_mark_halts(self):
        s, c, d = make(); s.on_mark("TESTUSDT", float("nan"))
        self.assertTrue(s.halted); self.assertIn("bad_data", s.halt_reasons())

    def test_14_halted_still_allows_reduce_only_exit(self):
        s, c, d = self.opened("LONG"); s.on_regime("HIGH_VOL")
        self.assertFalse(s.open("e2", "TESTUSDT", "LONG", 1.0, 10.0, 9.95)["ok"])
        self.assertTrue(s.exit_fill("x1", 1.0, 10.0)["ok"])

    # 15
    def test_15_forbidden_strings(self):
        bad = ["binance" + ".com", "f" + "api", "test" + "net", "w" + "ss://", "x-mbx-" + "apikey",
               "signature" + "=", "hm" + "ac", "/" + "order", "http" + "://", "https" + "://"]
        imp = re.compile(r"^\s*(import|from)\s+(socket|ssl|urllib|http|requests|aiohttp|websockets?|ccxt|"
                         r"hm" r"ac|asyncio)\b", re.M)
        n = 0
        for base in (FUT, os.path.dirname(os.path.abspath(__file__))):
            for dp, _, fs in os.walk(base):
                for f in fs:
                    if f.endswith((".py", ".json", ".md", ".sha256")) or f == "SHA256SUMS":
                        txt = open(os.path.join(dp, f), encoding="utf-8").read(); n += 1
                        for b in bad:
                            self.assertNotIn(b, txt.lower(), (f, b))
                        self.assertIsNone(imp.search(txt), f)
        self.assertGreaterEqual(n, 5)

    # steering (a): round DOWN to step, never up
    def test_S1_round_down_then_min_notional(self):
        s, c, d = make(); s.on_mark("TESTUSDT", 10.0)
        r = s.open("e1", "TESTUSDT", "LONG", 0.49, 10.0, 9.95)    # floor -> 0.4 -> 4.0 < 5 (round-up 0.5 would pass)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "below_min_notional")
        r = s.open("e2", "TESTUSDT", "LONG", 0.59, 10.0, 9.95)    # floor -> 0.5 -> 5.0 ok
        self.assertTrue(r["ok"]); self.assertAlmostEqual(s.position["qty"], 0.5, 12)

    # steering (b): funding allowance in worst case
    def test_S2_eth_short_worst_case_rejected(self):
        s, c, d = make(); s.on_mark("ETHUSDT", 2170.0)
        # qty .01 @2170 = 21.7; stop +1% = 2191.7; 21.7*(1.0+0.5+0.8+0.05)% = 21.7*2.35% = 0.50995 > 0.50
        r = s.open("e1", "ETHUSDT", "SHORT", 0.01, 2170.0, 2191.7)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "worst_case_gt_cap")
        self.assertAlmostEqual(r["worst_case"], 0.50995, 9)

    def test_S2_eth_short_worst_case_accepted(self):
        s, c, d = make(); s.on_mark("ETHUSDT", 2120.0)
        r = s.open("e1", "ETHUSDT", "SHORT", 0.01, 2120.0, 2141.2)  # 21.2*2.35% = 0.4982
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.4982, 9)

    def test_S2_funding_allowance_matters(self):
        s, c, d = make(cfg=dict(BASE_CFG, funding_allowance_pct=0.0)); s.on_mark("ETHUSDT", 2170.0)
        r = s.open("e1", "ETHUSDT", "SHORT", 0.01, 2170.0, 2191.7)  # 21.7*2.30% = 0.4991 accepted w/o allowance
        self.assertTrue(r["ok"], r)


    # E5: liquidation incl. liquidation fee, ETH 1x isolated; shipped stop is 1.0% only (1.4/1.7 kept as geometry checks)
    # LONG 1x: LP = EP*(1-1/L)/(1-MMR-LF) = 0 -> distance 100%.
    # SHORT 1x: LP = EP*(1+1/L)/(1+MMR+LF) = 2*2000/1.0165 = 3935.0713231677... -> distance 96.7536%.
    def test_E5_liq_vs_stop_long_short(self):
        s, c, d = make()
        self.assertEqual(s.liq_price("ETHUSDT", "LONG", 2000.0), 0.0)
        self.assertAlmostEqual(s.liq_price("ETHUSDT", "SHORT", 2000.0), 3935.0713231677, 6)
        for pct, long_stop, short_stop in ((1.0, 1980.0, 2020.0), (1.4, 1972.0, 2028.0), (1.7, 1966.0, 2034.0)):
            # stop distance pct of entry vs liq distance: LONG 100% > pct ; SHORT 96.7536% > pct
            self.assertAlmostEqual((2000.0 - long_stop) / 2000.0 * 100, pct, 9)
            self.assertAlmostEqual((short_stop - 2000.0) / 2000.0 * 100, pct, 9)
            self.assertGreater(long_stop, s.liq_price("ETHUSDT", "LONG", 2000.0))
            self.assertLess(short_stop, s.liq_price("ETHUSDT", "SHORT", 2000.0))
            self.assertAlmostEqual((s.liq_price("ETHUSDT", "SHORT", 2000.0) - 2000.0) / 2000.0 * 100,
                                   96.75356615838, 6)

    def test_E5_constructed_liq_before_stop_rejected(self):
        # synthetic MMR 0.97: SHORT LP = 2*2000/(1+0.97+0.0125) = 4000/1.9825 = 2017.6545 (0.8827% away)
        # stop 1.0% = 2020 lies beyond LP -> reject (worst case 0.01*20+... would pass: 20*2.35% = 0.47)
        fix = json.loads(json.dumps(FIX)); fix["symbols"]["ETHUSDT"]["maintenance_margin_rate"]["value"] = 0.97
        s, c, d = make(fix=fix); s.on_mark("ETHUSDT", 2000.0)
        self.assertAlmostEqual(s.liq_price("ETHUSDT", "SHORT", 2000.0), 4000 / 1.9825, 9)
        r = s.open("e1", "ETHUSDT", "SHORT", 0.01, 2000.0, 2020.0)
        self.assertFalse(r["ok"]); self.assertEqual(r["reason"], "liquidation_before_stop")

    # R1c: futures_r1 cost profile removed entirely (Risk: cost changes need separate approval)
    def test_P0_no_cost_profile(self):
        cfg = json.load(open(os.path.join(FUT, "risk_config.json")))
        self.assertNotIn("profiles", cfg); self.assertEqual(cfg["stress_rt_pct"], 0.40)
        from futures import sim as m
        self.assertFalse(hasattr(m.FuturesSim, "enable_profile"))
        src = open(m.__file__).read()
        self.assertNotIn("futures_r1", src); self.assertNotIn("profile", src)

    # E7: funding with stale mark -> persisted halt, not a silent 0.0
    def test_E7_funding_stale_mark_halts_persistently(self):
        s, c, d = self.opened("LONG")
        c.t += 61
        r = s.apply_funding(0.0001)
        self.assertIsNone(r)
        self.assertIn("funding_stale_data", s.halt_reasons())
        self.assertAlmostEqual(s.position["funding"], 0.0, 12)
        s2 = reopen(d, c)
        self.assertTrue(s2.halted); self.assertIn("funding_stale_data", s2.halt_reasons())


    # R1c item 2: config notional and stop-distance bounds (shipped values)
    # Shipped limits loaded from futures/risk_config.json (stress 0.40 per Risk directive); legacy unit tests keep their own BASE_CFG (0.80).
    with open(os.path.join(FUT, "risk_config.json")) as _f:
        SHIPPED = json.load(_f)                # tests track the actual shipped limits file

    def test_C0_shipped_config_has_bounds(self):
        cfg = json.load(open(os.path.join(FUT, "risk_config.json")))
        for k, v in (("min_notional_usd", 20), ("max_notional_usd", 25.6), ("stop_min_pct", 1.0), ("stop_max_pct", 1.0)):
            self.assertEqual(cfg[k], v, k)

    def test_C0_missing_bound_key_halts(self):
        cfg = dict(self.SHIPPED); del cfg["stop_max_pct"]
        s, c, d = make(cfg=cfg)
        self.assertIn("config_invalid", s.halt_reasons())

    def test_C1_notional_2570_rejected(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2570.0)
        # 0.01*2570 = 25.70 > 25.6 (stop 1.0% = 2544.30)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2570.0, 2544.3)["reason"], "notional_above_cfg_max")

    def test_C2_notional_1999_rejected(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 1999.0)
        # 0.01*1999 = 19.99 < 20 (stop 1.0% = 1979.01)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 1999.0, 1979.01)["reason"], "notional_below_cfg_min")

    def test_C3_stop_09pct_rejected(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1982.0)["reason"], "stop_too_tight")
        self.assertEqual(s.open("e2", "ETHUSDT", "SHORT", 0.01, 2000.0, 2018.0)["reason"], "stop_too_tight")

    def test_C4_stop_18pct_rejected(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1964.0)["reason"], "stop_too_wide")
        self.assertEqual(s.open("e2", "ETHUSDT", "SHORT", 0.01, 2000.0, 2036.0)["reason"], "stop_too_wide")

    def test_C5_boundary_20_and_stop_10_accepted_real_cap(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        # 20 notional, stop 1.0%: worst = 0.20 + 20*0.95% (0.19) = 0.39 <= 0.50
        r = s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1980.0)
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.39, 9)

    def test_C6_boundary_256_and_stop_10_bounds(self):
        # New bounds: notional <= 25.6, stop exactly 1.0%. 25.6*1.95% = 0.4992 <= 0.50 passes the real cap.
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2560.0)
        r = s.open("e1", "ETHUSDT", "SHORT", 0.01, 2560.0, 2585.6)   # 25.60, stop +1.0%
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 25.6 * 0.0195, 9)
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1966.0)["reason"], "stop_too_wide")   # 1.7% now out
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2700.0)
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2700.0, 2673.0)["reason"], "notional_above_cfg_max")

    # Owner-approved limits (2026-10-22): max_notional_usd 27 -> 25.6, stop_max_pct 1.7 -> 1.0
    def test_L1_shipped_new_limits(self):
        self.assertEqual(self.SHIPPED["max_notional_usd"], 25.6)
        self.assertEqual(self.SHIPPED["stop_max_pct"], 1.0)
        self.assertEqual(self.SHIPPED["stop_min_pct"], 1.0)
        self.assertEqual(self.SHIPPED["min_notional_usd"], 20)
        self.assertEqual(self.SHIPPED["max_loss_usd"], 0.5); self.assertEqual(self.SHIPPED["max_leverage"], 1)

    def test_L2_notional_2561_rejected_by_bound(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2561.0)
        # 25.61 at 1.0% stop: worst 25.61*1.95% = 0.499395 <= 0.50, so only the notional bound rejects
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2561.0, 2535.39)["reason"], "notional_above_cfg_max")

    def test_L3_stop_101pct_rejected_by_bound(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        # 20 at 1.01%: worst 20*1.96% = 0.392 <= 0.50, so only the stop bound rejects
        self.assertEqual(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1979.8)["reason"], "stop_too_wide")
        self.assertEqual(s.open("e2", "ETHUSDT", "SHORT", 0.01, 2000.0, 2020.2)["reason"], "stop_too_wide")

    def test_L4_boundary_256_at_10pct_accepted_real_cap(self):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2560.0)
        r = s.open("e1", "ETHUSDT", "LONG", 0.01, 2560.0, 2534.4)   # 25.60, stop 1.0%: 25.6*1.95% = 0.4992
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.4992, 9)

    # R1c item 3: gap-through-stop realized loss > $0.50 -> persisted halt, refuse opens (LONG, SHORT, restart)
    def _gap(self, side, stop, gap_mark):
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        self.assertTrue(s.open("e1", "ETHUSDT", side, 0.01, 2000.0, stop)["ok"])
        s.on_mark("ETHUSDT", gap_mark); s.tick()
        self.assertIsNone(s.position)
        return s, c, d

    def test_G1_long_gap_through_stop_halts(self):
        s, c, d = self._gap("LONG", 1980.0, 1940.0)
        # gross 0.01*(1940-2000) = -0.60 ; fees 0.0005*20 + 0.0005*19.40 = 0.0197 -> net -0.6197
        self.assertAlmostEqual(s.closed[-1]["net"], -0.6197, 9)
        self.assertIn("loss_cap_breach", s.halt_reasons())
        s.on_mark("ETHUSDT", 2000.0)
        self.assertEqual(s.open("e2", "ETHUSDT", "LONG", 0.01, 2000.0, 1980.0)["reason"], "halted")

    def test_G2_short_gap_through_stop_halts(self):
        s, c, d = self._gap("SHORT", 2020.0, 2060.0)
        # gross 0.01*(2000-2060) = -0.60 ; fees 0.01 + 0.0103 = 0.0203 -> net -0.6203
        self.assertAlmostEqual(s.closed[-1]["net"], -0.6203, 9)
        self.assertIn("loss_cap_breach", s.halt_reasons())
        s.on_mark("ETHUSDT", 2000.0)
        self.assertEqual(s.open("e2", "ETHUSDT", "SHORT", 0.01, 2000.0, 2020.0)["reason"], "halted")

    def test_G3_gap_halt_survives_restart_both_sides(self):
        for side, stop, gm in (("LONG", 1980.0, 1940.0), ("SHORT", 2020.0, 2060.0)):
            s, c, d = self._gap(side, stop, gm)
            s2 = reopen(d, c)
            self.assertTrue(s2.halted); self.assertIn("loss_cap_breach", s2.halt_reasons())
            self.assertIsNone(s2.position)
            s2.on_mark("ETHUSDT", 2000.0)
            self.assertEqual(s2.open("e9", "ETHUSDT", side, 0.01, 2000.0, stop)["reason"], "halted")

    def test_G4_gap_with_funding_counts(self):
        # LONG 0.01@2000 stop 1980; funding +0.01 at mark 2000 -> LONG pays 0.01*2000*0.01 = 0.20
        # gap fill 1965: gross -0.35, fees 0.01 + 0.009825 -> net -0.35 - 0.019825 - 0.20 = -0.569825 > 0.50 -> halt
        # (without funding it would be -0.369825, no halt)
        s, c, d = make(cfg=self.SHIPPED); s.on_mark("ETHUSDT", 2000.0)
        self.assertTrue(s.open("e1", "ETHUSDT", "LONG", 0.01, 2000.0, 1980.0)["ok"])
        self.assertAlmostEqual(s.apply_funding(0.01), -0.20, 9)
        s.on_mark("ETHUSDT", 1965.0); s.tick()
        self.assertEqual(s.closed[-1]["exit_reason"], "stop")
        self.assertAlmostEqual(s.closed[-1]["net"], -0.569825, 9)
        self.assertIn("loss_cap_breach", s.halt_reasons())

    def test_G5_within_cap_no_halt(self):
        s, c, d = self._gap("LONG", 1980.0, 1978.0)
        # gross -0.22, fees 0.01 + 0.00989 -> net -0.23989 <= 0.50 -> no halt
        self.assertAlmostEqual(s.closed[-1]["net"], -0.23989, 9); self.assertFalse(s.halted)


    # Risk directive: stress 0.40% -> add-on 0.40 + 0.5 gap + 0.05 funding = 0.95%; cap $0.50 unchanged
    def test_D0_shipped_stress_040(self):
        cfg = json.load(open(os.path.join(FUT, "risk_config.json")))
        self.assertEqual(cfg["stress_rt_pct"], 0.40); self.assertEqual(cfg["max_loss_usd"], 0.50)
        self.assertEqual(cfg["gap_allowance_pct"], 0.50); self.assertEqual(cfg["funding_allowance_pct"], 0.05)

    # Cap hand-calcs (D2-D5) use the pre-2026-10-22 wide bounds (27 / 1.7%) to isolate the $0.50 cap;
    # under the shipped bounds (25.6 / 1.0%) the bound check rejects first (asserted in each test).
    WIDE_BOUNDS = dict(SHIPPED, max_notional_usd=27, stop_max_pct=1.7)

    def _d(self, px, stop, side="LONG", cfg=None):
        s, c, d = make(cfg=cfg or self.SHIPPED); s.on_mark("ETHUSDT", px)
        return s.open("e1", "ETHUSDT", side, 0.01, px, stop)

    def test_D1_256_stop_10_accepted(self):
        r = self._d(2560.0, 2534.4)            # 25.6 * 1.95% = 0.4992
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.4992, 9)

    def test_D2_257_stop_10_rejected_by_cap(self):
        self.assertEqual(self._d(2570.0, 2544.3)["reason"], "notional_above_cfg_max")   # shipped bounds
        r = self._d(2570.0, 2544.3, cfg=self.WIDE_BOUNDS)            # 25.7 * 1.95% = 0.50115 > 0.50
        self.assertEqual(r["reason"], "worst_case_gt_cap"); self.assertAlmostEqual(r["worst_case"], 0.50115, 9)

    def test_D3_20_stop_154_accepted(self):
        self.assertEqual(self._d(2000.0, 1969.2)["reason"], "stop_too_wide")   # shipped bounds
        r = self._d(2000.0, 1969.2, cfg=self.WIDE_BOUNDS)            # 20 * (1.54+0.95)% = 20*2.49% = 0.498 ; (1.55% would be exactly 0.50)
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.498, 9)

    def test_D4_20_stop_156_rejected_by_cap(self):
        self.assertEqual(self._d(2000.0, 1968.8)["reason"], "stop_too_wide")   # shipped bounds
        r = self._d(2000.0, 1968.8, cfg=self.WIDE_BOUNDS)            # 20 * 2.51% = 0.502
        self.assertEqual(r["reason"], "worst_case_gt_cap"); self.assertAlmostEqual(r["worst_case"], 0.502, 9)

    def test_D5_20_stop_160_rejected_by_cap(self):
        self.assertEqual(self._d(2000.0, 1968.0)["reason"], "stop_too_wide")   # shipped bounds
        r = self._d(2000.0, 1968.0, cfg=self.WIDE_BOUNDS)            # 20 * 2.55% = 0.51
        self.assertEqual(r["reason"], "worst_case_gt_cap"); self.assertAlmostEqual(r["worst_case"], 0.51, 9)

    def test_D6_short_side_same_math(self):
        r = self._d(2560.0, 2585.6, "SHORT")   # 25.6, stop +1.0% -> 0.4992
        self.assertTrue(r["ok"], r); self.assertAlmostEqual(r["worst_case"], 0.4992, 9)


if __name__ == "__main__":
    unittest.main()
