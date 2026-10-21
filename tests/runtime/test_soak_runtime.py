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
    def _rt(self):
        rt = Runtime(os.path.join(self.d, "s"), self.clock, engineering_edge_factor=1.0,
                     runtime_config=cfg_copy(self.d, funding_source="assumed_replay"))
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
