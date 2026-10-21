"""Owner decision 2026-10-22 04:22 ICT (paper/replay only): G4 daily-loss halt, G6 drawdown controls and the
T-057 $90 ruin floor are DISABLED by locked flags (default false). Disabled = no halt/no risk reduction, but the
journal records what would have happened (counterfactual). Flags only valid in PAPER/REPLAY.
Flag=true variants proving the original behaviour live in test_runtime.py (halts=True)."""
import hashlib, json, os, shutil, tempfile, unittest
from paperbot.clock import ManualClock
from paperbot.config import ModeRefused
from paperbot.runtime.runtime import Runtime, RefuseStart, ApprovalRefused, RUNTIME_CONFIG, load_locked

T0 = 1767225600
H, M = 3600, 60
FLAGS = ("daily_loss_halt_enabled", "dd_controls_enabled", "ruin_floor_enabled")


def b(t, o, l=None):
    return {"open_time": t, "open": o, "high": o, "low": min(o, l or o), "close": o}


def cfg_copy(root, **upd):
    d = tempfile.mkdtemp(dir=root); p = os.path.join(d, "runtime_config.json")
    c = json.load(open(RUNTIME_CONFIG)); c.update(upd); raw = json.dumps(c).encode()
    open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def rt(self, **kw):
        kw.setdefault("engineering_edge_factor", 1.0)
        return Runtime(os.path.join(self.d, "s"), self.clock, **kw)

    def feed(self, rt, bar):
        self.clock.set(bar["open_time"] + rt.interval); rt.on_bar(bar)

    def warm(self, rt, t, n=4):
        for i in range(n):
            self.feed(rt, b(t + i * M, 2000.0))
        return t + n * M

    def trade(self, rt, t, nxt):
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, nxt(t + M)); self.feed(rt, b(t + 2 * M, 2000.0))
        return t + 3 * M

    def ev(self, rt, kind, sub=None):
        return [p for _, _, p in rt.j.events(kind) if sub is None or p.get("kind") == sub]


class TestFlags(Base):
    def test_F0_shipped_flags_false(self):
        c = load_locked(RUNTIME_CONFIG)
        self.assertIs(c["daily_loss_halt_enabled"], False); self.assertIs(c["dd_controls_enabled"], False)
        self.assertIs(c["ruin_floor_enabled"], False)                    # owner confirmed removal 04:30 ICT; veto lifted
        self.assertEqual(c["ruin_floor_usd"], 90.0)
        self.assertEqual((c["daily_loss_usd"], c["dd_reduce_pct"], c["dd_halt_pct"], c["risk_pct"]), (1.0, 2.0, 4.0, 0.005))

    def test_F1_disabled_flags_refused_outside_paper_replay(self):
        for m in ("TESTNET", "LIVE_DISABLED"):
            with self.assertRaises(RefuseStart, msg=m):
                Runtime(self.d, self.clock, mode=m)
            for f in FLAGS:                                              # any single false flag refuses
                cp = cfg_copy(self.d, **{k: (k != f) for k in FLAGS})
                with self.assertRaises(RefuseStart, msg=(m, f)):
                    Runtime(self.d, self.clock, mode=m, runtime_config=cp)
            with self.assertRaises(ModeRefused):                         # all true: normal mode refusal still applies
                Runtime(self.d, self.clock, mode=m, runtime_config=cfg_copy(self.d, **{k: True for k in FLAGS}))
        for m in ("PAPER", "REPLAY"):
            Runtime(tempfile.mkdtemp(dir=self.d), self.clock, mode=m)

    # scenario 2 / 3 (disabled): no G4, counterfactual journaled, entries continue
    def test_F2_daily_loss_disabled_no_halt_records(self):
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        for _ in range(5):
            t = self.trade(rt, t, lambda tt: b(tt, 2000.0, l=1979.0))  # stop loss 0.33552 each
        day = str(T0 // 86400)
        self.assertLessEqual(rt.state["day_net"][day], -1.0)
        self.assertNotIn("G4", rt.closed_gates()); self.assertEqual(rt.active_halts(), {})
        self.assertEqual(len([p for p in self.ev(rt, "FILL") if p["leg"] == "open"]), 5)
        cf = self.ev(rt, "DECISION", "g4_disabled_would_close")
        self.assertEqual(len(cf), 1); self.assertEqual(cf[0]["day"], day); self.assertLessEqual(cf[0]["day_net"], -1.0)
        tm = self.ev(rt, "TRADE_METRICS")
        self.assertEqual([m["consecutive_losses"] for m in tm], [1, 2, 3, 4, 5])
        self.assertTrue(all(m["signal_status"] == "UNVALIDATED_SIGNAL" for m in tm))
        self.assertEqual([m["g4_would_close"] for m in tm], [False, False, True, True, True])
        self.assertEqual(len({p["notional"] for p in self.ev(rt, "FILL") if p["leg"] == "open"}), 1)

    # scenario 3b / 10 / 14-DD (disabled): no risk halving, no DD halt, records
    def test_F3_dd_disabled_no_reduce_no_halt_records(self):
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        t = self.trade(rt, t, lambda tt: b(tt, 1650.0))                 # gap: ~-4.3 -> DD > 4%
        self.assertGreaterEqual(rt.dd_pct(), 4.0)
        self.assertEqual(rt.state["risk_mult"], 1.0); self.assertEqual(rt.active_halts(), {})
        self.assertNotIn("G6", rt.closed_gates())
        kinds = [p["kind"] for p in self.ev(rt, "DECISION")]
        self.assertIn("dd_reduce_disabled_would_apply", kinds); self.assertIn("dd_halt_disabled_would_halt", kinds)
        m = self.ev(rt, "TRADE_METRICS")[-1]
        self.assertGreaterEqual(m["dd_pct"], 4.0); self.assertEqual(m["g6_would_mult"], 0.0)
        t = self.trade(rt, t, lambda tt: b(tt, 2000.0))                 # next entry allowed, full size
        opens = [p for p in self.ev(rt, "FILL") if p["leg"] == "open"]
        self.assertEqual(len(opens), 2); self.assertEqual(opens[1]["notional"], 24.0)
        # test 14 DD part: nothing to clear; terminal halts (kept) still refuse approval
        rt.on_http_status(451)
        json.dump({"A": {"approver": "owner", "reason": "x", "halt_id": "G5:http451"}}, open(rt.approvals_path, "w"))
        with self.assertRaises(ApprovalRefused):
            rt.clear_halt("A")
        self.assertFalse(any(h["gate"] == "G6" for h in rt.state["halts"].values()))

    # scenario 12 (disabled): daily ES exhausted then restart -> still no G4, entries continue
    def test_F4_restart_no_g4_when_disabled(self):
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        t = self.trade(rt, t, lambda tt: b(tt, 1900.0))                 # -1.2 - fees
        del rt
        rt = self.rt(); self.assertNotIn("G4", rt.closed_gates())
        t = self.warm(rt, t, n=1)
        t = self.trade(rt, t, lambda tt: b(tt, 2000.0))
        self.assertEqual(len([p for p in self.ev(rt, "FILL") if p["leg"] == "open"]), 2)

    def test_F5_ruin_floor(self):
        rt = self.rt(equity=92.0, runtime_config=cfg_copy(self.d, ruin_floor_enabled=False))
        t = self.warm(rt, T0 + 1 * H)                                   # flag=false variant
        t = self.trade(rt, t, lambda tt: b(tt, 1650.0))
        self.assertLess(rt.equity(), 90.0)
        self.assertNotIn("G12", rt.closed_gates())
        self.assertEqual(len(self.ev(rt, "DECISION", "ruin_floor_disabled_would_halt")), 1)
        self.assertTrue(self.ev(rt, "TRADE_METRICS")[-1]["ruin_would_halt"])
        self.assertEqual(rt.active_halts(), {}); self.assertEqual(rt.state["halts"], {})        # flag=false: no halt
        cf = self.ev(rt, "DECISION", "ruin_floor_disabled_would_halt")[0]
        self.assertLess(cf["equity"], 90.0)
        m = self.ev(rt, "TRADE_METRICS")[-1]
        self.assertEqual(m["flags"]["ruin_floor_enabled"], False); self.assertLess(m["equity"], 90.0)
        self.d2 = tempfile.mkdtemp(dir=self.d); self.clock = ManualClock(T0)
        rt = Runtime(self.d2, self.clock, equity=92.0, engineering_edge_factor=1.0,
                     runtime_config=cfg_copy(self.d, ruin_floor_enabled=True))                # flag=true variant
        t = self.warm(rt, T0 + 1 * H); t = self.trade(rt, t, lambda tt: b(tt, 1650.0))
        self.assertIn("G12", rt.closed_gates())
        self.assertTrue(any(h["gate"] == "G12" for h in rt.active_halts().values()))

    def test_F6_trade_metrics_and_report_labels(self):
        rt = self.rt(runtime_config=cfg_copy(self.d, funding_source="assumed_replay")); t = self.warm(rt, T0 + 7 * H + 40 * M)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else ("EXIT" if bar["open_time"] == t + 30 * M else None)
        for k in range(31):
            self.feed(rt, b(t + k * M, 2000.0))                          # crosses 08:00 -> assumed funding
        m = self.ev(rt, "TRADE_METRICS")[0]
        for k in ("dd_pct", "day_net", "rolling_7d_net", "consecutive_losses", "signal_status", "trade_net",
                  "equity", "hwm", "wallet", "fees", "funding", "funding_modes", "g4_would_close", "g6_would_mult",
                  "ruin_would_halt", "flags"):
            self.assertIn(k, m)
        self.assertAlmostEqual(m["trade_net"], -0.096 - 0.0024, 12)
        self.assertEqual(m["funding_modes"], ["assumed_replay"])
        self.assertAlmostEqual(m["rolling_7d_net"], m["day_net"], 12)
        self.clock.set(T0 + 86400 + M); rt.on_bar(b(T0 + 86400, 2000.0))
        rep = self.ev(rt, "DAILY_REPORT")[0]
        self.assertEqual(rep["signal_status"], "UNVALIDATED_SIGNAL"); self.assertEqual(rep["funding_modes"], ["assumed_replay"])
        self.assertEqual(rep["flags"], {k: False for k in FLAGS})

    def test_F8_default_runtime_no_floor_halt_below_90(self):
        rt = self.rt(equity=92.0); t = self.warm(rt, T0 + 1 * H)                # shipped config
        t = self.trade(rt, t, lambda tt: b(tt, 1650.0))
        self.assertLess(rt.equity(), 90.0)
        self.assertNotIn("G12", rt.closed_gates()); self.assertEqual(rt.state["halts"], {})
        self.assertEqual(len(self.ev(rt, "DECISION", "ruin_floor_disabled_would_halt")), 1)
        m = self.ev(rt, "TRADE_METRICS")[-1]
        self.assertTrue(m["ruin_would_halt"]); self.assertIs(m["flags"]["ruin_floor_enabled"], False)

    def test_F7_floor_blocks_entries_monitoring_continues(self):
        fl = cfg_copy(self.d, ruin_floor_enabled=True)                          # flag=true variant (temp config)
        rt = self.rt(equity=92.0, runtime_config=fl); t = self.warm(rt, T0 + 1 * H)
        t = self.trade(rt, t, lambda tt: b(tt, 1650.0))
        self.assertLess(rt.equity(), 90.0); self.assertIn("G12", rt.closed_gates())
        hb0, bars0 = rt.hb_seq, len(rt.j.events("BAR"))
        rt.signal = lambda bar, r: "LONG"
        for i in range(10):
            self.feed(rt, b(t + i * M, 2000.0))
        self.assertEqual(len([p for p in self.ev(rt, "FILL") if p["leg"] == "open"]), 1)   # no new entries
        self.assertEqual(rt.hb_seq, hb0 + 10); self.assertEqual(len(rt.j.events("BAR")), bars0 + 10)
        self.assertEqual(rt.health.state, "OK")
        hb = json.loads(open(rt.health_path).read())
        self.assertEqual(hb["monitor"], "RUNNING"); self.assertIn("G12", hb["closed_gates"])
        self.assertTrue(all("G12" in p["closed_gates"] for p in self.ev(rt, "DECISION", "entry_blocked")))
        del rt
        rt = self.rt(runtime_config=fl); self.assertIn("G12", rt.closed_gates())  # persists across restart


if __name__ == "__main__":
    unittest.main()
