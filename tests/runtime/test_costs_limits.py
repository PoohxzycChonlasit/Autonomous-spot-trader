"""Repair round 1 (Risk Officer + Validator): stress cost 0.40% RT charged in fills/P&L/G4, base 0.20% logged
as informational only, funding paid/received (actual and assumed-replay), 0.95% buffer never charged,
limits from futures/risk_config.json (one source of truth) + verify_risk_config() + AGG_RISK_CAP 0.66.
Hand calcs: ETHUSDT entry 2000, qty 0.012 -> notional 24.00."""
import hashlib, json, os, shutil, tempfile, unittest
from unittest import mock
from paperbot.clock import ManualClock
from paperbot.core import virtual_ledger_r3 as R3
from paperbot.runtime import runtime as RT
from paperbot.runtime.runtime import Runtime, RefuseStart, size_from_equity, check_order, RISK_CONFIG

T0 = 1767225600
H, M = 3600, 60


def b(t, o, l=None, h=None):
    return {"open_time": t, "open": o, "high": max(o, h or o), "low": min(o, l or o), "close": o}


def assumed_cfg(root, **upd):
    """Locked temp copy with funding_source=assumed_replay (hand calcs at the assumed 0.01%/8h rate)."""
    d = tempfile.mkdtemp(dir=root); p = os.path.join(d, "runtime_config.json")
    c = json.load(open(RT.RUNTIME_CONFIG)); c.update(funding_source="assumed_replay", **upd); raw = json.dumps(c).encode()
    open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def feed(self, rt, bar):
        self.clock.set(bar["open_time"] + rt.interval); rt.on_bar(bar)

    def opened(self, side, start=T0 + 7 * H + 50 * M, **kw):
        rt = Runtime(self.d, self.clock, engineering_edge_factor=1.0, **kw)
        for i in range(4):
            self.feed(rt, b(start - (4 - i) * M, 2000.0))
        rt.signal = lambda bar, r: side if bar["open_time"] == start else None
        self.feed(rt, b(start, 2000.0))
        self.assertEqual(rt.state["position"]["notional"], 24.0)
        return rt

    def day(self, rt):
        return rt.state["day_net"][str(self.clock.now() // 86400)]

    def risk_copy(self, **upd):
        d = tempfile.mkdtemp(dir=self.d); p = os.path.join(d, "risk_config.json")
        cfg = json.load(open(RISK_CONFIG)); cfg.update(upd); raw = json.dumps(cfg).encode()
        open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
        return p


class TestCosts(Base):
    def test_C1_round_trip_deducts_exactly_040pct(self):
        rt = self.opened("LONG")
        self.assertAlmostEqual(self.day(rt), -0.048, 12)                 # 24 * 0.20% entry side
        rt.signal = lambda bar, r: "EXIT"
        self.feed(rt, b(T0 + 7 * H + 51 * M, 2000.0))
        self.assertAlmostEqual(self.day(rt), -0.096, 12)                 # 24 * 0.40% = 0.096 (no funding crossed)
        self.assertAlmostEqual(rt.state["wallet"], 100.0 - 0.096, 12)
        f = [p for _, _, p in rt.j.events("FILL")]
        self.assertAlmostEqual(f[0]["fee"] + f[1]["fee"], 0.096, 12)
        self.assertAlmostEqual(f[0]["base_cost_info"] + f[1]["base_cost_info"], 0.048, 12)   # 0.20% RT, info only

    def test_C2_buffer_095_not_charged(self):
        rt = self.opened("LONG")
        rt.signal = lambda bar, r: "EXIT"
        self.feed(rt, b(T0 + 7 * H + 51 * M, 2000.0))
        self.assertNotAlmostEqual(-self.day(rt), 24 * 0.0095, 6)          # 0.228 would be the buffer
        self.assertNotAlmostEqual(-self.day(rt), 24 * (0.0095 + 0.004), 6)
        self.assertAlmostEqual(-self.day(rt), 24 * 0.004, 12)

    def test_C3_funding_paid_actual_changes_g4_exactly(self):
        rt = self.opened("LONG")
        before = self.day(rt); self.clock.set(T0 + 8 * H)
        rt.on_funding(0.0001)                                            # LONG pays 24 * 0.01% = 0.0024
        self.assertAlmostEqual(self.day(rt) - before, -0.0024, 12)
        ev = rt.j.events("FUNDING")[-1][2]
        self.assertEqual((ev["mode"], ev["funding_ts"]), ("actual", T0 + 8 * H)); self.assertAlmostEqual(ev["amount"], -0.0024, 12)

    def test_C4_funding_received_actual_changes_g4_exactly(self):
        rt = self.opened("SHORT")
        before = self.day(rt); self.clock.set(T0 + 8 * H)
        rt.on_funding(0.0001)                                            # SHORT receives +0.0024
        self.assertAlmostEqual(self.day(rt) - before, 0.0024, 12)
        self.feed(rt, b(T0 + 7 * H + 59 * M, 2000.0))                    # bar closing 08:00: no second charge
        self.assertEqual(len(rt.j.events("FUNDING")), 1)

    def test_C5_assumed_replay_funding_charged_as_paid_both_sides(self):
        for side in ("LONG", "SHORT"):
            self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0)
            rt = self.opened(side, runtime_config=assumed_cfg(self.d))
            before = self.day(rt)
            for k in range(1, 11):                                       # crosses 08:00 once
                self.feed(rt, b(T0 + 7 * H + 50 * M + k * M, 2000.0))
            ev = [p for _, _, p in rt.j.events("FUNDING")]
            self.assertEqual(len(ev), 1, side); self.assertEqual(ev[0]["mode"], "assumed_replay")
            rate = rt.cfg["replay_funding_rate_per_8h"]
            self.assertAlmostEqual(ev[0]["amount"], -24 * rate, 12)       # conservative: always paid
            self.assertAlmostEqual(self.day(rt) - before, -24 * rate, 12)

    def test_C6_g4_counts_funding(self):
        from tests.runtime.test_runtime import halts_config
        rt = self.opened("LONG", runtime_config=halts_config(self.d))      # flag=true variant
        rt.state["day_net"]                                               # day net -0.048 after entry
        self.clock.set(T0 + 8 * H)
        rt.on_funding(0.0397)                                             # 24 * 3.97% = 0.9528 -> -1.0008
        self.assertIn("G4", rt.closed_gates())

    def test_C7_daily_report_has_separate_cost_lines(self):
        rt = self.opened("LONG"); self.clock.set(T0 + 8 * H); rt.on_funding(0.0001)
        rt.signal = lambda bar, r: "EXIT"
        self.feed(rt, b(T0 + 8 * H, 2000.0))
        self.clock.set(T0 + 86400 + M); rt.on_bar(b(T0 + 86400, 2000.0))
        rep = rt.j.events("DAILY_REPORT")[0][2]
        self.assertAlmostEqual(rep["fees_stress_040"], 0.096, 12)
        self.assertAlmostEqual(rep["cost_base_020_info"], 0.048, 12)
        self.assertAlmostEqual(rep["funding"], -0.0024, 12)
        self.assertAlmostEqual(rep["realized_net"], -0.096 - 0.0024, 12)


class TestCostsFlagsOff(Base):
    def test_C6b_funding_counted_in_day_net_flags_off(self):
        rt = self.opened("LONG"); self.clock.set(T0 + 8 * H); rt.on_funding(0.0397)
        self.assertAlmostEqual(self.day(rt), -0.048 - 0.9528, 12); self.assertNotIn("G4", rt.closed_gates())
        self.assertEqual(rt.j.events("DECISION")[-1][2]["kind"], "g4_disabled_would_close")


class TestLimits(Base):
    def test_L1_check_order_rejects_from_config(self):
        cfg = json.load(open(RISK_CONFIG))
        mx, st, cap = cfg["max_notional_usd"], cfg["stop_max_pct"] / 100, cfg["max_loss_usd"]
        buf = (cfg["stress_rt_pct"] + cfg["gap_allowance_pct"] + cfg["funding_allowance_pct"]) / 100
        self.assertIsNone(check_order(cfg, mx, st))
        self.assertEqual(check_order(cfg, mx + 0.01, st), "notional_above_cfg_max")
        self.assertEqual(check_order(cfg, 20.0, st + 0.0001), "stop_not_fixed")
        self.assertEqual(check_order(cfg, 20.0, st - 0.0001), "stop_not_fixed")
        wide = dict(cfg, max_notional_usd=40)
        self.assertEqual(check_order(wide, cap / (st + buf) + 0.1, st), "worst_case_gt_cap")
        self.assertIsNone(check_order(wide, cap / (st + buf) - 0.01, st))

    def test_L2_config_change_changes_runtime_limit(self):
        rt = Runtime(self.d, self.clock, risk_config=self.risk_copy(max_notional_usd=22))
        s = size_from_equity(100.0, 2000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0)
        self.assertEqual((s["qty"], s["notional"]), (0.011, 22.0))

    def test_L3_sha_mismatch_and_bad_stop_refuse_start(self):
        p = self.risk_copy(); open(p + ".sha256", "w").write("0" * 64)
        with self.assertRaises(RefuseStart):
            Runtime(tempfile.mkdtemp(dir=self.d), self.clock, risk_config=p)
        with self.assertRaises(RefuseStart):                              # stop must be fixed (min == max)
            Runtime(tempfile.mkdtemp(dir=self.d), self.clock, risk_config=self.risk_copy(stop_max_pct=1.2))

    def test_L4_verify_risk_config_called(self):
        with mock.patch.object(RT, "verify_risk_config", side_effect=RT.RiskConfigError("x")):
            with self.assertRaises(RefuseStart):
                Runtime(self.d, self.clock)
        with mock.patch.object(RT, "verify_risk_config", wraps=RT.verify_risk_config) as v:
            Runtime(tempfile.mkdtemp(dir=self.d), self.clock); self.assertEqual(v.call_count, 1)

    def test_L5_agg_risk_cap_from_r3(self):
        self.assertIs(RT.AGG_RISK_CAP, R3.AGG_RISK_CAP)
        cfg = json.load(open(RISK_CONFIG)); rc = json.load(open(RT.RUNTIME_CONFIG))
        s = size_from_equity(100.0, 2000.0, "ETHUSDT", cfg, rc, 1.0, open_risk=0.30)   # 0.30 + 0.468 > 0.66
        self.assertEqual((s["status"], s["reason"]), ("SKIP", "aggregate_risk_gt_0.66"))
        s = size_from_equity(100.0, 2000.0, "ETHUSDT", cfg, rc, 1.0, open_risk=0.0)
        self.assertAlmostEqual(s["worst_case"], 24 * 0.0195, 12); self.assertEqual(s["status"], "OK")

    def test_L6_no_duplicated_limit_values_in_runtime_config(self):
        rc = json.load(open(RT.RUNTIME_CONFIG))
        for k in ("max_notional_usd", "min_notional_usd", "stop_max_pct", "stop_min_pct", "max_loss_usd",
                  "stress_rt_pct", "max_leverage", "agg_risk_cap"):
            self.assertNotIn(k, rc)


if __name__ == "__main__":
    unittest.main()


class TestLateFunding(Base):
    """Bars resume after skipping funding times: each missed 00/08/16 UTC time charged once, on ITS UTC day."""

    def _gap(self):
        rt = self.opened("LONG", start=T0 + 15 * H + 50 * M, runtime_config=assumed_cfg(self.d))   # day1 15:50, 24
        self.feed(rt, b(T0 + 86400 + 5 * M, 2000.0))                    # resumes day2 00:06 (gap)
        return rt

    def test_LF1_two_missed_times_across_midnight_each_on_own_day(self):
        rt = self._gap()
        d1, d2 = str(T0 // 86400), str(T0 // 86400 + 1)
        ev = [p for _, _, p in rt.j.events("FUNDING")]
        self.assertEqual([(p["funding_ts"], p["day"]) for p in ev], [(T0 + 16 * H, d1), (T0 + 86400, d2)])
        for p in ev:
            self.assertAlmostEqual(p["amount"], -24 * 0.0001, 12)
        self.assertAlmostEqual(rt.state["day_net"][d1], -0.048 - 0.0024, 12)
        # day2: 00:00 funding + late_flat close (gross 0 at 2000, stress fee 0.048) on the resume bar
        self.assertAlmostEqual(rt.state["day_net"][d2], -0.0024 - 0.048, 12)
        self.assertAlmostEqual(rt.rolling_net(7), -0.048 - 0.0048 - 0.048, 12)
        rep = [p for _, _, p in rt.j.events("DAILY_REPORT") if p["day"] == d1][0]
        self.assertAlmostEqual(rep["funding"], -0.0024, 12)              # day1 report includes its 16:00 charge

    def test_LF2_no_double_charge_when_actual_prints_later(self):
        rt = self._gap()
        d1 = str(T0 // 86400); before = dict(rt.state["day_net"])
        rt.on_funding(0.0001, funding_ts=T0 + 16 * H); rt.on_funding(0.0001, funding_ts=T0 + 86400)
        self.feed(rt, b(T0 + 86400 + 6 * M, 2000.0)); rt.on_silence()
        self.assertEqual(len(rt.j.events("FUNDING")), 2)
        self.assertEqual(rt.state["day_net"], before)
        self.assertAlmostEqual(rt.state["day_net"][d1], -0.048 - 0.0024, 12)

    def test_LF3_g4_attributed_to_funding_day(self):
        rt = self.opened("LONG", start=T0 + 15 * H + 50 * M,
                         runtime_config=assumed_cfg(self.d, daily_loss_halt_enabled=True, dd_controls_enabled=True))
        rt.cfg = dict(rt.cfg, replay_funding_rate_per_8h=0.04)          # in-memory only: 24 x 4% = 0.96 per time
        self.feed(rt, b(T0 + 86400 + 5 * M, 2000.0))
        d1 = str(T0 // 86400)
        self.assertAlmostEqual(rt.state["day_net"][d1], -0.048 - 0.96, 12)
        self.assertIn("G4:" + d1, rt.state["halts"])                    # halt attributed to day1 (expired by now)
        d2 = str(T0 // 86400 + 1)                                       # day2: -0.96 funding - 0.048 late_flat fee
        self.assertAlmostEqual(rt.state["day_net"][d2], -0.96 - 0.048, 12)
        self.assertIn("G4:" + d2, rt.state["halts"]); self.assertIn("G4", rt.closed_gates())


class TestOvernightGap(Base):
    """First bar after a gap that skipped 23:55 UTC with a position open: close at once at that bar's real price
    (its open) plus stress cost, reason 'late_flat'. Late funding charged at the pre-gap mark: mark_source='last_known'."""

    def test_O1_late_flat_on_first_bar_after_gap(self):
        rt = self.opened("LONG", start=T0 + 22 * H + 50 * M, runtime_config=assumed_cfg(self.d))
        self.feed(rt, {"open_time": T0 + 86400 + 5 * M, "open": 1990.0, "high": 2010.0, "low": 1985.0, "close": 2005.0})
        self.assertIsNone(rt.state["position"])
        closes = [p for _, _, p in rt.j.events("FILL") if p["leg"] == "close"]
        self.assertEqual(len(closes), 1)
        c = closes[0]
        self.assertEqual((c["reason"], c["price"]), ("late_flat", 1990.0))
        self.assertAlmostEqual(c["fee"], 0.012 * 1990.0 * 0.002, 12)             # stress 0.20%/side
        self.assertAlmostEqual(c["gross"], 0.012 * (1990.0 - 2000.0), 12)
        self.assertEqual(c["day"], str(T0 // 86400 + 1))

    def test_O2_no_late_flat_without_gap(self):
        rt = self.opened("LONG", start=T0 + 22 * H + 50 * M, runtime_config=assumed_cfg(self.d))
        self.feed(rt, b(T0 + 22 * H + 51 * M, 2000.0))
        self.assertIsNotNone(rt.state["position"])
        self.assertEqual([p for _, _, p in rt.j.events("FILL") if p["leg"] == "close"], [])

    def test_O3_late_funding_mark_source_last_known(self):
        rt = self.opened("LONG", start=T0 + 15 * H + 50 * M, runtime_config=assumed_cfg(self.d))
        self.feed(rt, b(T0 + 86400 + 5 * M, 2000.0))
        ev = [p for _, _, p in rt.j.events("FUNDING")]
        self.assertEqual([p.get("mark_source") for p in ev], ["last_known", "last_known"])
        rt2d = tempfile.mkdtemp(dir=self.d); self.clock = ManualClock(T0); self.d = rt2d
        rt = self.opened("LONG", start=T0 + 7 * H + 50 * M, runtime_config=assumed_cfg(rt2d))
        for k in range(1, 12):
            self.feed(rt, b(T0 + 7 * H + 50 * M + k * M, 2000.0))
        self.assertEqual([p.get("mark_source") for _, _, p in rt.j.events("FUNDING")], ["bar_close"])


class TestStaleMarkFlat(Base):
    """Session-flat with NO bars (silence past 23:55): closed at the last-known mark -> estimated price.
    Labelled late_flat_stale_mark, excluded from main stats/expectancy, reported separately; run DATA_DEGRADED."""

    def _run(self, stale):
        rt = self.opened("LONG", start=T0 + 20 * H, runtime_config=assumed_cfg(self.d))
        rt.signal = lambda bar, r: "EXIT" if bar["open_time"] == T0 + 20 * H + M else None
        self.feed(rt, b(T0 + 20 * H + M, 2010.0))                      # normal trade: +0.12 - fees
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == T0 + 22 * H + 50 * M else None
        for k in range(170):                                            # 20:02 .. 22:51 continuous
            self.feed(rt, b(T0 + 20 * H + 2 * M + k * M, 2000.0))
        if stale:
            self.clock.set(T0 + 23 * H + 56 * M); rt.on_silence()      # no bars: flat at last mark
        return rt

    def test_S1_label_and_estimated_price(self):
        rt = self._run(True)
        self.assertIsNone(rt.state["position"])
        c = [p for _, _, p in rt.j.events("FILL") if p["leg"] == "close"][-1]
        self.assertEqual(c["reason"], "late_flat_stale_mark")
        self.assertEqual(c.get("exit_source"), "last_known_mark"); self.assertIs(c.get("price_estimated"), True)
        m = rt.j.events("TRADE_METRICS")[-1][2]
        self.assertIs(m.get("price_estimated"), True); self.assertEqual(m.get("exit_source"), "last_known_mark")

    def test_S2_excluded_from_main_stats_reported_separately_run_degraded(self):
        rt = self._run(True)
        summ = getattr(rt, "summary", None); self.assertIsNotNone(summ, "summary() missing")
        s = summ()
        tm = [p for _, _, p in rt.j.events("TRADE_METRICS")]
        good, bad = tm[0], tm[1]
        self.assertEqual(s["main"]["trades"], 1)
        self.assertAlmostEqual(s["main"]["net"], good["trade_net"], 12)
        self.assertAlmostEqual(s["main"]["expectancy"], good["trade_net"], 12)
        self.assertEqual(s["stale_mark"]["trades"], 1); self.assertAlmostEqual(s["stale_mark"]["net"], bad["trade_net"], 12)
        self.assertEqual(s["run_status"], "DATA_DEGRADED")
        st = [p for _, _, p in rt.j.events("RUN_STATUS")]
        self.assertEqual(st[-1]["status"], "DATA_DEGRADED"); self.assertEqual(st[-1]["stale_mark_trades"], 1)

    def test_S3_clean_run_ok(self):
        rt = self._run(False)
        summ = getattr(rt, "summary", None); self.assertIsNotNone(summ, "summary() missing")
        s = summ()
        self.assertEqual((s["run_status"], s["stale_mark"]["trades"], s["main"]["trades"]), ("OK", 0, 1))

    def test_S4_daily_report_separates_stale(self):
        rt = self._run(True)
        self.clock.set(T0 + 86400 + M); rt.on_bar(b(T0 + 86400, 2000.0))
        rep = rt.j.events("DAILY_REPORT")[0][2]
        self.assertEqual(rep.get("stale_mark_trades"), 1); self.assertEqual(rep.get("run_status"), "DATA_DEGRADED")
