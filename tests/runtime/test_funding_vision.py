"""Real ETHUSDT funding (T-061 Binance Vision monthly fundingRate, Validator PASS), read-only from
/workspace/artifacts/T-061/raw via a local loader (no network). calc_time floored to the 8h boundary; booked
mode 'actual_vision'; past coverage (>= 2026-10-01) -> labelled assumed_replay fallback (or stop), never interpolated.
Reports show actual_vision and assumed_replay side by side, NOT comparable as edge evidence."""
import hashlib, importlib, importlib.util, json, os, shutil, tempfile, unittest
from paperbot.clock import ManualClock
from paperbot.runtime.runtime import Runtime, RUNTIME_CONFIG

T0 = 1767225600                       # 2026-01-01T00:00:00Z
H, M = 3600, 60
END = 1790812800                      # 2026-10-01T00:00:00Z (exclusive)
SEP30_1550 = 1790783400


def b(t, o):
    return {"open_time": t, "open": o, "high": o, "low": o, "close": o}


def cfg_copy(root, **upd):
    d = tempfile.mkdtemp(dir=root); p = os.path.join(d, "runtime_config.json")
    c = json.load(open(RUNTIME_CONFIG)); c.update(upd); raw = json.dumps(c).encode()
    open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
    return p


def fv():
    spec = importlib.util.find_spec("paperbot.runtime.funding_vision")
    return importlib.import_module("paperbot.runtime.funding_vision") if spec else None


class TestLoader(unittest.TestCase):
    def test_V0_shipped_config_uses_actual_vision(self):
        c = json.load(open(RUNTIME_CONFIG))
        self.assertEqual(c.get("funding_source"), "actual_vision")
        self.assertEqual(c.get("funding_fallback"), "assumed_replay_labelled")
        self.assertEqual(c.get("funding_vision_dir"), "artifacts/T-061/raw")   # data-root relative (win 6)
        self.assertEqual(c.get("funding_vision_sha256sums_sha256"),
                         "8c68f0c7ec56d2856a5807f333c245ddc031248977a6a0a1ef6ec34acfdf70b3")
        self.assertEqual(c.get("funding_vision_end_exclusive"), END)

    def test_V1_floor_to_8h_boundary_and_cutoff(self):
        m = fv(); self.assertIsNotNone(m, "funding_vision loader missing")
        rows = ["calc_time,funding_interval_hours,last_funding_rate",
                "1767225600031,8,0.00010000",            # +31 ms -> 2026-01-01T00:00:00Z
                "1767254400000,8,-0.00020000",
                "1790812800002,8,0.00050000"]            # 2026-10-01 -> excluded (never use 2026-10+)
        t = m.parse_rows(rows, END)
        self.assertEqual(t, {1767225600: 0.0001, 1767254400: -0.0002})
        with self.assertRaises(ValueError):
            m.parse_rows(rows[:1] + ["1767225600000,4,0.0001"], END)   # non-8h interval refused

    def test_V2_real_artifact_loads_verified(self):
        m = fv(); self.assertIsNotNone(m, "funding_vision loader missing")
        c = json.load(open(RUNTIME_CONFIG))
        t, meta = m.load_vision_funding(c["funding_vision_dir"], c["funding_vision_sha256sums"],
                                        c["funding_vision_sha256sums_sha256"], END)
        self.assertEqual(len(t), 5295); self.assertTrue(all(k % 28800 == 0 for k in t))
        self.assertEqual(min(t), 1638316800); self.assertEqual(max(t), 1790784000)
        self.assertEqual(t[1638374400], 0.0001)                       # source row 1638374400001 (+1 ms)
        self.assertEqual(t[T0 + 8 * H], 0.00008799)                    # source row 1767254400002
        self.assertEqual(meta["files"], 58)
        with self.assertRaises(ValueError):
            m.load_vision_funding(c["funding_vision_dir"], c["funding_vision_sha256sums"], "0" * 64, END)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def feed(self, rt, bar):
        self.clock.set(bar["open_time"] + rt.interval); rt.on_bar(bar)

    def opened(self, side, start, **kw):
        self.clock.set(start - 5 * M)
        rt = Runtime(os.path.join(self.d, "s"), self.clock, engineering_edge_factor=1.0, **kw)
        for i in range(4):
            self.feed(rt, b(start - (4 - i) * M, 2000.0))
        rt.signal = lambda bar, r: side if bar["open_time"] == start else None
        self.feed(rt, b(start, 2000.0)); self.assertEqual(rt.state["position"]["notional"], 24.0)
        return rt


class TestRuntimeVision(Base):
    def test_V3_actual_vision_booked_signed_exact(self):
        for side, sign in (("LONG", -1), ("SHORT", 1)):
            self.d = tempfile.mkdtemp()
            rt = self.opened(side, T0 + 7 * H + 50 * M)
            day = str(T0 // 86400); before = rt.state["day_net"][day]
            for k in range(1, 12):
                self.feed(rt, b(T0 + 7 * H + 50 * M + k * M, 2000.0))
            ev = [p for _, _, p in rt.j.events("FUNDING")]
            self.assertEqual(len(ev), 1, side); self.assertEqual(ev[0]["mode"], "actual_vision")
            self.assertEqual(ev[0]["rate"], 0.00008799)
            self.assertAlmostEqual(ev[0]["amount"], sign * 24 * 0.00008799, 12)
            self.assertAlmostEqual(ev[0]["shadow_assumed_replay"], -24 * 0.0001, 12)
            self.assertAlmostEqual(rt.state["day_net"][day] - before, sign * 24 * 0.00008799, 12)

    def test_V4_report_side_by_side(self):
        rt = self.opened("LONG", T0 + 7 * H + 50 * M)
        rt.signal = lambda bar, r: "EXIT" if bar["open_time"] == T0 + 8 * H + 5 * M else None
        for k in range(1, 20):
            self.feed(rt, b(T0 + 7 * H + 50 * M + k * M, 2000.0))
        self.clock.set(T0 + 86400 + M); rt.on_bar(b(T0 + 86400, 2000.0))
        rep = rt.j.events("DAILY_REPORT")[0][2]
        self.assertEqual(rep.get("funding_booked_mode"), "actual_vision")
        self.assertAlmostEqual(rep["funding_actual_vision"], -24 * 0.00008799, 12)
        self.assertAlmostEqual(rep["funding_assumed_replay"], -24 * 0.0001, 12)
        self.assertAlmostEqual(rep["realized_net_assumed_replay"], rep["realized_net"] - rep["funding_actual_vision"]
                               + rep["funding_assumed_replay"], 12)
        self.assertEqual(rep["funding_comparison_label"], "SIDE_BY_SIDE_NOT_COMPARABLE_AS_EDGE_EVIDENCE")

    def test_V5_past_coverage_falls_back_labelled_never_interpolates(self):
        rt = self.opened("LONG", SEP30_1550)
        self.feed(rt, b(END + 5 * M, 2000.0))                           # gap past coverage end
        ev = [p for _, _, p in rt.j.events("FUNDING")]
        self.assertEqual([(p["funding_ts"], p["mode"]) for p in ev],
                         [(SEP30_1550 + 10 * M, "actual_vision"), (END, "assumed_replay")])
        self.assertEqual(ev[0]["rate"], 0.00003478)
        self.assertTrue(ev[1]["fallback"]); self.assertEqual(ev[1]["fallback_reason"], "no_vision_data_at_ts")
        self.assertEqual(ev[1]["rate"], 0.0001)                          # assumed rate, not interpolated

    def test_V6_fallback_stop_closes_entries(self):
        rt = self.opened("LONG", SEP30_1550, runtime_config=cfg_copy(self.d, funding_fallback="stop"))
        self.feed(rt, b(END + 5 * M, 2000.0))
        ev = [p for _, _, p in rt.j.events("FUNDING")]
        self.assertEqual([p["mode"] for p in ev], ["actual_vision"])
        self.assertTrue(any(h["reason"] == "funding_data_unavailable" for h in rt.active_halts().values()))
        self.assertIn("G5", rt.closed_gates())


if __name__ == "__main__":
    unittest.main()
