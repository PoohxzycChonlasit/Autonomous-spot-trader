"""Soak prerequisites in the runtime (tests-first). Piece 3: min equity. Piece 4: unknown_order_terminal."""
import hashlib, json, os, shutil, tempfile, unittest
from paperbot.clock import ManualClock
from paperbot.runtime.runtime import Runtime, PaperBroker, RUNTIME_CONFIG

T0 = 1767225600
H, M = 3600, 60


def b(t, o):
    return {"open_time": t, "open": o, "high": o, "low": o, "close": o}


def cfg_copy(root, **upd):
    d = tempfile.mkdtemp(dir=root); p = os.path.join(d, "runtime_config.json")
    c = json.load(open(RUNTIME_CONFIG)); c.update(upd); raw = json.dumps(c).encode()
    open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0 + H)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def feed(self, rt, bar):
        self.clock.set(bar["open_time"] + 60); rt.on_bar(bar)

    def warm(self, rt, t):
        for i in range(4):
            self.feed(rt, b(t + i * M, 2000.0))
        return t + 4 * M


class TestMinEquity(Base):
    def _rt(self, soak=True):                       # MIN_EQUITY journal events are soak-only (golden test C)
        rt = Runtime(os.path.join(self.d, "s%d" % soak), self.clock, engineering_edge_factor=1.0, soak=soak,
                     runtime_config=cfg_copy(self.d, funding_source="assumed_replay", unknown_order_terminal=soak))
        t = self.warm(rt, T0 + H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 1990.0)); self.feed(rt, b(t + 2 * M, 2000.0))
        return rt, t

    def test_M1_state_and_journal(self):
        rt, t = self._rt()                                              # entry fee 0.048, mark 1990: -0.12
        self.assertAlmostEqual(rt.state.get("min_equity") or 0.0, 100.0 - 0.048 - 0.12, 12)
        self.assertEqual(rt.state.get("min_equity_ts"), t + 2 * M)
        ev = [p for _, _, p in rt.j.events("MIN_EQUITY")]
        self.assertTrue(ev); self.assertAlmostEqual(ev[-1]["equity"], 99.832, 12)

    def test_M2_heartbeat(self):
        rt, t = self._rt()
        hb = json.loads(open(rt.hb_path).read().splitlines()[-1])
        self.assertAlmostEqual(hb.get("min_equity") or 0.0, 99.832, 12); self.assertEqual(hb.get("min_equity_ts"), t + 2 * M)

    def test_M3_summary(self):
        rt, t = self._rt()
        s = rt.summary()
        self.assertAlmostEqual(s.get("min_equity") or 0.0, 99.832, 12)
        self.assertEqual(s.get("min_equity_ts_utc"), "2026-01-01T01:06:00Z")


if __name__ == "__main__":
    unittest.main()

    def test_M4_nonsoak_tracks_in_memory_without_journal_events(self):
        rt, t = self._rt(soak=False)
        self.assertEqual(list(rt.j.events("MIN_EQUITY")), [])
        self.assertAlmostEqual(rt.summary().get("min_equity") or 0.0, 99.832, 12)
        self.assertEqual(rt.summary().get("min_equity_ts_utc"), "2026-01-01T01:06:00Z")


class TestUnknownTerminal(Base):
    """Piece 4: soak-only locked key unknown_order_terminal (tighten only). Runtime(soak=True) requires it true."""

    def mk(self, soak=False, **cfg):
        kw = {"engineering_edge_factor": 1.0, "broker": PaperBroker(fault=lambda cid: "timeout")}
        if cfg:
            kw["runtime_config"] = cfg_copy(self.d, **cfg)
        if soak:
            kw["soak"] = True
        return Runtime(os.path.join(self.d, "s%d" % len(os.listdir(self.d))), self.clock, **kw)

    def test_U0_shipped_default_false(self):
        self.assertIs(json.load(open(RUNTIME_CONFIG)).get("unknown_order_terminal"), False)

    def test_U1_unknown_is_immediate_permanent_halt(self):
        try:
            rt = self.mk(soak=True, unknown_order_terminal=True)
        except TypeError:
            self.fail("Runtime has no soak mode")
        t = self.warm(rt, T0 + H); rt.signal = lambda bar, r: "LONG"
        self.feed(rt, b(t, 2000.0))
        h = [x for x in rt.active_halts().values() if x["gate"] == "G11"]
        self.assertEqual([x["clearable"] for x in h], ["never"])
        self.assertEqual(rt.state["run_status"], "HALTED")
        rt.broker.resolve(rt.state["cids"][0], "FILLED")
        for i in range(1, 4):
            self.feed(rt, b(t + i * M, 2000.0))
        self.assertEqual(sum(rt.broker.submits.values()), 1); self.assertIsNone(rt.state["position"])   # no retry
        self.assertEqual(rt.state["run_status"], "HALTED")

    def test_U2_http451_marks_halted(self):
        rt = self.mk(); rt.on_http_status(451)
        self.assertEqual(rt.state["run_status"], "HALTED")

    def test_U3_halted_is_terminal_over_data_degraded(self):
        rt = self.mk(); rt.on_http_status(451)
        rt._ev("RUN_STATUS", {"status": "DATA_DEGRADED", "stale_mark_trades": 1}, event_id="x")
        self.assertEqual(rt.state["run_status"], "HALTED")

    def test_U4_soak_with_loosened_key_refuses_start(self):
        from paperbot.runtime.runtime import RefuseStart
        for val in (False, 0, "true", None):
            with self.assertRaises((RefuseStart, TypeError), msg=val) as c:
                self.mk(soak=True, unknown_order_terminal=val)
            self.assertIsInstance(c.exception, RefuseStart, val)

    def test_U5_other_modes_unaffected(self):
        rt = self.mk()                                                  # shipped config, not soak
        t = self.warm(rt, T0 + H); rt.signal = lambda bar, r: "LONG"
        self.feed(rt, b(t, 2000.0))
        self.assertIn("G11", rt.closed_gates()); self.assertEqual(rt.active_halts(), {})
        self.assertEqual(rt.state["run_status"], "OK")
        rt.broker.resolve(rt.state["cids"][0], "FILLED"); self.feed(rt, b(t + M, 2000.0))
        self.assertIsNotNone(rt.state["position"]); self.assertNotIn("G11", rt.closed_gates())
