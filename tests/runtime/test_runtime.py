"""G-07 runtime tests: design v4 scenarios 1-13, R-3 approvals (14), data-validation dedup (15), invariants.
ManualClock only, no network. Prices synthetic unless stated. ENGINEERING_TEST (edge_factor forced to 1)."""
import json, os, shutil, sqlite3, tempfile, unittest
from paperbot.clock import ManualClock
from paperbot.config import ModeRefused
from paperbot.runtime.runtime import (Runtime, RefuseStart, ApprovalRefused, PaperBroker, size_from_equity,
                                      RISK_CONFIG, RUNTIME_CONFIG, STRATEGY_CONFIG, load_locked, minute_of_day)
from paperbot.runtime.sources import LiveSource, ReplaySource
from paperbot.runtime.health import backoff_delay, OK, STALE, DOWN, RESYNCING
from paperbot.runtime.journal import ChainJournal, iso_utc
import random

T0 = 1767225600          # 2026-01-01T00:00:00Z
H, M = 3600, 60
FIX = os.path.join(os.path.dirname(__file__), "fixture_ETHUSDT_aggTrades_2022-09-06_slice.json")


def b(t, o, h=None, l=None, c=None):
    c = o if c is None else c
    return {"open_time": t, "open": o, "high": max(o, c, h or o), "low": min(o, c, l or o), "close": c}


def halts_config(root):
    import hashlib
    p = os.path.join(root, "_cfg_halts", "runtime_config.json")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p)); c = json.load(open(RUNTIME_CONFIG))
        c.update(daily_loss_halt_enabled=True, dd_controls_enabled=True); raw = json.dumps(c).encode()
        open(p, "wb").write(raw); open(p + ".sha256", "w").write(hashlib.sha256(raw).hexdigest())
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.clock = ManualClock(T0)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    halts = False          # True = owner flags G4/G6 enabled (original T-057 behaviour), via a locked temp copy

    def rt(self, **kw):
        kw.setdefault("engineering_edge_factor", 1.0)
        if self.halts:
            kw.setdefault("runtime_config", halts_config(self.d))
        return Runtime(self.d, self.clock, **kw)

    def feed(self, rt, bar, lag=0):
        self.clock.set(bar["open_time"] + rt.interval + lag); rt.on_bar(bar)

    def warm(self, rt, t, n=4, px=2000.0):
        for i in range(n):
            self.feed(rt, b(t + i * M, px))
        return t + n * M

    def fills(self, rt, leg=None):
        return [p for _, _, p in rt.j.events("FILL") if leg is None or p["leg"] == leg]

    def decisions(self, rt, kind):
        return [p for _, _, p in rt.j.events("DECISION") if p["kind"] == kind]

    def assert_chain(self, rt):
        self.assertEqual(rt.j.verify(), (True, "ok"))
        self.assertEqual(rt.j.check_snapshot(rt.j.replay()), (True, "ok"))
        self.assertEqual(rt.j.replay(), json.loads(json.dumps(rt.state)))

    def lose(self, rt, t, exit_px=None):
        """entry at 2000 on bar t, then stop (1980) or signal exit at exit_px on bar t+1, flat bar t+2."""
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else ("EXIT" if exit_px and bar["open_time"] == t + M else None)
        self.feed(rt, b(t, 2000.0))
        self.feed(rt, b(t + M, 2000.0, l=1979.0, c=1990.0) if not exit_px else b(t + M, exit_px))
        self.feed(rt, b(t + 2 * M, 2000.0))
        return t + 3 * M


class TestScenarios(Base):
    # 1. 24h continuous replay
    def test_01_24h_replay(self):
        bars = []
        for i in range(1440):
            px = 2000.0 + (i % 40) - 20
            bars.append(b(T0 + i * M, px, px + 3, px - 3, px + 1))
        rt = self.rt(signal=lambda bar, r: ("LONG" if (bar["open_time"] - T0) % (120 * M) == 0 else
                                            ("EXIT" if (bar["open_time"] - T0) % (120 * M) == 30 * M else None)))
        src = ReplaySource({T0 // 86400: bars})
        rt.run_replay(src)
        hb = [json.loads(l) for l in open(rt.hb_path)]
        self.assertEqual([h["seq"] for h in hb], list(range(1, len(hb) + 1)))
        self.assertEqual(len(hb), 1440)
        opens = [r for r in rt.j.rows() if r[3] == "FILL" and json.loads(r[4])["leg"] == "open"]
        self.assertGreater(len(opens), 0)
        for r in opens:
            hh, mm = int(r[2][11:13]), int(r[2][14:16])
            self.assertTrue(60 <= hh * 60 + mm <= 22 * 60 + 55, r[2])
        self.assertIsNone(rt.state["position"])
        net = sum((p["gross"] if p["leg"] == "close" else 0) - p["fee"] for p in self.fills(rt)) + \
            sum(p["amount"] for _, _, p in rt.j.events("FUNDING"))
        self.assertAlmostEqual(rt.state["wallet"], 100.0 + net, 9)
        self.assert_chain(rt)

    # 2. Day boundary with G4 tripped
    def test_02_day_boundary(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 22 * H + 40 * M)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 1900.0))          # gap through stop: -1.2 - fees
        self.assertIn("G4", rt.closed_gates())
        tt = t + 2 * M
        while tt + M < T0 + 86400:                                         # through bar closing 23:59
            self.feed(rt, b(tt, 1900.0)); tt += M
        self.assertIn("G4", rt.closed_gates())
        self.feed(rt, b(tt, 1900.0))                                       # closes exactly 00:00 UTC
        self.assertEqual(self.clock.now(), T0 + 86400)
        self.assertNotIn("G4", rt.closed_gates())
        reps = [p for _, _, p in rt.j.events("DAILY_REPORT")]
        self.assertEqual([r["day"] for r in reps], [str(T0 // 86400)])
        self.assertEqual(reps[0]["label"], "NOT A PROFIT FORECAST")
        hb = json.loads(open(rt.health_path).read())
        self.assertEqual(hb["ts_utc"], "2026-01-02T00:00:00Z"); self.assertEqual(hb["ts_bkk"], "2026-01-02T07:00:00+07:00")

    # 3. wins then losses: no martingale, no profit cap, G4 at -1.00, DD 2% halves / 4% halts
    def test_03_wins_losses_and_thresholds(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        for _ in range(10):                                                 # 10 wins day 1
            rt.signal = (lambda tt: lambda bar, r: "LONG" if bar["open_time"] == tt else ("EXIT" if bar["open_time"] == tt + M else None))(t)
            self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 2020.0)); self.feed(rt, b(t + 2 * M, 2000.0)); t += 3 * M
        self.assertEqual(len(self.fills(rt, "close")), 10)                  # no profit cap
        win_notional = [p["notional"] for p in self.fills(rt, "open")]
        t = self.warm(rt, T0 + 86400 + 1 * H)
        n_loss = 0
        for _ in range(20):                                             # bounded: never loop forever (04:25 hang)
            if "G4" in rt.closed_gates():
                break
            t = self.lose(rt, t); n_loss += 1
        else:
            self.fail("G4 never closed within 20 losses")
        day = str((T0 + 86400) // 86400)
        self.assertLessEqual(rt.state["day_net"][day], -1.0)
        self.assertGreater(rt.state["day_net"][day] - self.fills(rt, "close")[-1]["gross"] + self.fills(rt, "close")[-1]["fee"]
                           + self.fills(rt, "open")[-1]["fee"], -1.0)          # previous trade was still above -1.00
        loss_notional = [p["notional"] for p in self.fills(rt, "open")][10:]
        self.assertTrue(all(n <= min(win_notional) + 1e-9 for n in loss_notional))   # no size escalation
        self.assertEqual(n_loss, 3)                                    # 0.33552 each at 0.40% stress RT: 3 -> -1.00656
        self.assertEqual(rt.health.state, OK)
        for _ in range(6):                                                   # remaining signals blocked by G4
            t = self.lose(rt, t)
        self.assertEqual(len(self.fills(rt, "open")), 13)
        self.assertTrue(any("G4" in p["closed_gates"] for p in self.decisions(rt, "entry_blocked")))

    def test_03b_drawdown_2pct_halves_4pct_halts(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 1845.0))      # loss 1.86 + fees 0.048+0.04428 = 1.95228 -> DD 1.952%
        self.assertLess(rt.dd_pct(), 2.0); self.assertEqual(rt.state["risk_mult"], 1.0)
        rt2d = T0 + 86400 + 1 * H; t = self.warm(rt, rt2d)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.assertEqual(rt.state["position"]["notional"], 24.0)
        self.feed(rt, b(t + M, 1999.0, l=1999.0, c=1999.0))                # unrealized -0.012, fees -> DD >= 2%
        self.assertGreaterEqual(rt.dd_pct(), 2.0); self.assertEqual(rt.state["risk_mult"], 0.5)
        self.assertEqual(rt.health.state, OK)
        self.feed(rt, b(t + 2 * M, 1650.0))                                # gap: equity far below 96% of HWM
        self.assertGreaterEqual(rt.dd_pct(), 4.0)
        self.assertIn("G6", rt.closed_gates()); self.assertEqual(rt.state["risk_mult"], 0.0)
        mults = [p["mult"] for _, _, p in rt.j.events("RISK_MULT")]
        self.assertEqual(mults, [0.5, 0.0])
        sz = size_from_equity(rt.equity(), 2000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0, 0.5)
        self.assertEqual(sz["status"], "SKIP")                             # halved budget 0.25 -> notional < 20: SKIP

    # 4. immediate rescan
    def test_04_immediate_rescan(self):
        rt = self.rt(); t = self.warm(rt, T0 + 2 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] in (t, t + 2 * M) else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 2000.0, l=1975.0))   # stop out
        self.feed(rt, b(t + 2 * M, 2000.0))                                       # new signal next bar
        opens = self.fills(rt, "open"); self.assertEqual(len(opens), 2)
        self.assertNotEqual(opens[0]["cid"], opens[1]["cid"])
        rt.signal = lambda bar, r: None
        self.feed(rt, b(t + 3 * M, 2000.0, l=1975.0)); self.feed(rt, b(t + 4 * M, 2000.0))
        self.assertEqual(len(self.fills(rt, "open")), 2)                          # no forced trade

    # 5. hold across midnight -> force flat at 23:55
    def test_05_force_flat_2355(self):
        rt = self.rt(); t = self.warm(rt, T0 + 22 * H + 45 * M)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0))
        while self.clock.now() < T0 + 23 * H + 55 * M:
            self.assertIsNotNone(rt.state["position"]); t += M; self.feed(rt, b(t, 2000.0))
        self.assertIsNone(rt.state["position"])
        self.assertEqual(self.fills(rt, "close")[-1]["reason"], "session_flat_23:55")
        while self.clock.now() < T0 + 86400:
            t += M; self.feed(rt, b(t, 2000.0))
        self.assertIsNone(rt.state["position"])

    # 6. stream interruption (synthetic): drop 15 bars
    def test_06_stream_gap_synthetic(self):
        rt = self.rt(); t = self.warm(rt, T0 + 3 * H, n=5)
        dropped = [b(t + i * M, 2000.0) for i in range(15)]
        rt.resync_fn = lambda a, z: [x for x in dropped if a < x["open_time"] < z]
        rt.signal = lambda bar, r: "LONG"
        states, delays = [], []
        for k in range(1, 16):
            self.clock.set(t + k * M)
            rt.on_silence(); states.append(rt.health.state)
            self.assertIn("G3", rt.closed_gates()) if rt.health.state != OK else None
        self.assertEqual(states[0], OK)                 # 60s quiet: not yet stale (> 2x interval)
        self.assertEqual(states[2], STALE)              # 180s quiet > 120s
        self.assertEqual(states[10], DOWN)              # 660s quiet > 600s
        d = rt.health.delays
        self.assertGreater(len(d), 0)
        for n, x in enumerate(d):
            nom = min(60, 1 * 2 ** n)
            self.assertTrue(0 <= x <= 60 and nom * 0.8 - 1e-9 <= x <= nom * 1.2 + 1e-9, (n, x))
        self.assertEqual(self.fills(rt, "open"), [])
        t2 = t + 15 * M
        self.feed(rt, b(t2, 2000.0))                    # gap -> resync replays the 15 backlog bars, not traded
        self.assertEqual(self.fills(rt, "open"), [])
        self.assertGreaterEqual(len(self.decisions(rt, "stale_signal")), 15)
        self.assertEqual(rt.health.state, RESYNCING)
        self.feed(rt, b(t2 + M, 2000.0))                # resync validated continuity: t2 is fresh bar 1, this is 2
        self.assertEqual(self.fills(rt, "open"), []); self.assertIn("G3", rt.closed_gates())
        self.feed(rt, b(t2 + 2 * M, 2000.0))            # 3rd fresh continuous bar -> OK, entry allowed
        self.assertEqual(rt.health.state, OK); self.assertEqual(len(self.fills(rt, "open")), 1)
        self.assertTrue(rt.j.events("ANOMALY"))

    # 6 (real data). ETHUSDT aggTrades 2022-09-06 5m slice: id skip + empty bars 206/207
    def test_06b_stream_gap_real_2022_09_06(self):
        """Real id structure and empty bars from 2022-09-06; prices synthetic."""
        fx = json.load(open(FIX))
        self.clock.set(fx["bars"][0]["open_time"])
        rt = self.rt(interval=300)
        entries_at = []
        rt.signal = lambda bar, r: "LONG" if bar.get("idx", 0) >= 205 else None
        stale_g3 = []
        for x in fx["bars"]:
            if x["cnt"] == 0:
                for q in (60, 240):                      # silence inside the empty 5m bar
                    self.clock.set(x["open_time"] + q); rt.on_silence(); stale_g3.append("G3" in rt.closed_gates())
                continue
            bar = dict(b(x["open_time"], 1600.0), idx=x["idx"], first_agg=x["first_agg"], last_agg=x["last_agg"],
                       agg_gaps=x["agg_id_gaps_in_bar"])
            n0 = len(self.fills(rt, "open"))
            self.feed(rt, bar)
            if len(self.fills(rt, "open")) > n0:
                entries_at.append(x["idx"])
        gaps = [p for _, _, p in rt.j.events("ANOMALY") if p["kind"] == "stream_gap"]
        self.assertEqual(gaps[0]["kind"], "stream_gap")
        self.assertEqual((gaps[0]["from"], gaps[0]["to"]), (fx["bars"][7]["open_time"], fx["bars"][10]["open_time"]))
        self.assertTrue(all(stale_g3))                   # G3 closed throughout the gap
        self.assertEqual(entries_at, [211])              # 205 (agg gap) and 208 (resync) and 209/210 (confirm) blocked
        blocked = self.decisions(rt, "entry_blocked") + self.decisions(rt, "stale_signal")
        self.assertEqual(len(blocked), 5)                # 205, 208, 209, 210 (G3) + 212 (G8b: position open)
        self.assertTrue(all("G3" in p["closed_gates"] for p in blocked[:4]))
        self.assertEqual(blocked[4]["closed_gates"], ["G8b"])
        self.assert_chain(rt)

    # 7. restart with open position
    def test_07_restart_open_position(self):
        rt = self.rt(); t = self.warm(rt, T0 + 4 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); pos = dict(rt.state["position"]); del rt
        rt = self.rt(signal=lambda bar, r: "LONG" if bar["open_time"] == t else None)
        self.assertEqual(rt.state["position"], pos)
        self.assertIn("G3", rt.closed_gates())                       # starts closed
        self.feed(rt, b(t, 2000.0))                                  # replayed entry bar: dropped
        self.assertEqual(len(self.fills(rt, "open")), 1)
        self.feed(rt, b(t + M, 2000.0))
        self.assertTrue(rt.ready); self.assertEqual(rt.closed_gates(), ["G8b"])
        self.feed(rt, b(t + 2 * M, 2000.0, l=1970.0))               # re-armed stop fires
        self.assertEqual(self.fills(rt, "close")[0]["price"], pos["stop"])
        self.assertEqual(len(self.decisions(rt, "stop_rearmed")), 1)
        self.assert_chain(rt)

    # 8. duplicate event + duplicate signal
    def test_08_duplicates(self):
        br = PaperBroker(); rt = self.rt(broker=br); t = self.warm(rt, T0 + 5 * H)
        rt.signal = lambda bar, r: "LONG"
        bar = b(t, 2000.0); self.feed(rt, bar); self.feed(rt, bar)
        self.assertEqual(len([1 for _, _, p in rt.j.events("BAR") if p["open_time"] == t]), 1)
        rt._try_entry("LONG", bar, False, True)                       # same signal again
        cid = self.fills(rt, "open")[0]["cid"]
        self.assertEqual(br.submits, {cid: 1}); self.assertEqual(len(self.fills(rt, "open")), 1)
        kinds = [p["kind"] for _, _, p in rt.j.events("ANOMALY")]
        self.assertIn("duplicate_or_out_of_order_bar", kinds); self.assertIn("duplicate_signal", kinds)
        self.assertEqual(rt.state["cids"], [cid])

    # 9. stale data and recovery
    def test_09_stale_and_recovery(self):
        rt = self.rt(); t = self.warm(rt, T0 + 6 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0), lag=200)
        self.assertEqual(len(self.decisions(rt, "stale_signal")), 1); self.assertEqual(self.fills(rt), [])
        self.assertIn("G3", rt.closed_gates())
        for i in (1, 2):
            self.feed(rt, b(t + i * M, 2000.0)); self.assertIn("G3", rt.closed_gates())
        self.feed(rt, b(t + 3 * M, 2000.0)); self.assertNotIn("G3", rt.closed_gates())

    # 10. risk halt while monitoring; persistence; DD halt not cleared by day roll
    def test_10_halt_while_monitoring(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 7 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 1650.0))
        g = rt.closed_gates(); self.assertIn("G4", g); self.assertIn("G6", g)
        hb0 = rt.hb_seq; n_bar = len(rt.j.events("BAR"))
        rt.signal = lambda bar, r: "LONG"
        for i in range(2, 6):
            self.feed(rt, b(t + i * M, 1650.0))
        self.assertEqual(rt.hb_seq, hb0 + 4); self.assertEqual(len(rt.j.events("BAR")), n_bar + 4)
        self.assertEqual(len(self.fills(rt, "open")), 1); self.assertEqual(rt.health.state, OK)
        del rt
        rt = self.rt(); g = rt.closed_gates(); self.assertIn("G4", g); self.assertIn("G6", g)
        self.clock.set(T0 + 86400 + 2 * H)
        g = rt.closed_gates(); self.assertNotIn("G4", g); self.assertIn("G6", g)

    # 11. consecutive losses below thresholds never stop
    def test_11_consecutive_losses_no_halt(self):
        for flags_on in (True, False):
            with self.subTest(halts=flags_on):
                self.tearDown(); self.setUp(); self.halts = flags_on
                self._t11()

    def _t11(self):
        rt = self.rt(); notionals = []
        for day in range(3):
            t = self.warm(rt, T0 + day * 86400 + 1 * H)
            for _ in range(2):
                t = self.lose(rt, t, exit_px=1990.0)       # 0.12 + 0.048 + 0.04776 = 0.21576 per loss
        self.assertEqual(len(self.fills(rt, "close")), 6)
        self.assertTrue(all(p["reason"] == "signal_exit" for p in self.fills(rt, "close")))
        self.assertEqual(rt.active_halts(), {})
        self.assertTrue(all(v > -1.0 for v in rt.state["day_net"].values())); self.assertLess(rt.dd_pct(), 2.0)
        self.assertEqual(rt.state["risk_mult"], 1.0)
        t = self.lose(rt, t, exit_px=1990.0)
        notionals = [p["notional"] for p in self.fills(rt, "open")]
        self.assertEqual(len(notionals), 7); self.assertEqual(set(notionals), {24.0})
        self.assertEqual(rt.health.state, OK)

    # 12. daily ES exhausted then restart same UTC day with an open position
    def test_12_daily_es_restart(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 1 * H)
        for _ in range(2):
            t = self.lose(rt, t)                                      # 2 x 0.33552
        t = self.lose(rt, t, exit_px=1984.0)                          # 0.287616 -> day net -0.958656
        self.assertGreater(rt.state["day_net"][str(T0 // 86400)], -1.0)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0))                                   # entry fee pushes day net <= -1.00
        self.assertIsNotNone(rt.state["position"]); self.assertIn("G4", rt.closed_gates())
        del rt
        rt = self.rt(signal=lambda bar, r: "LONG")
        self.assertIn("G4", rt.closed_gates()); self.assertIsNotNone(rt.state["position"])
        hb0 = rt.hb_seq
        self.feed(rt, b(t + M, 2000.0)); self.feed(rt, b(t + 2 * M, 2000.0, l=1975.0))   # stop managed
        self.assertIsNone(rt.state["position"])
        for i in range(3, 10):
            self.feed(rt, b(t + i * M, 2000.0))
        self.assertEqual(len(self.fills(rt, "open")), 4); self.assertGreater(rt.hb_seq, hb0)
        self.clock.set(T0 + 86400 - 1); self.assertIn("G4", rt.closed_gates())
        self.clock.set(T0 + 86400); self.assertNotIn("G4", rt.closed_gates())

    # 13. disconnect with unknown-status order
    def test_13_unknown_order(self):
        br = PaperBroker(fault=lambda cid: "timeout"); rt = self.rt(broker=br); t = self.warm(rt, T0 + 8 * H)
        rt.signal = lambda bar, r: "LONG"
        self.feed(rt, b(t, 2000.0))
        cid = rt.state["cids"][0]
        self.assertEqual(rt.state["intents"][cid]["status"], "UNKNOWN"); self.assertIn("G11", rt.closed_gates())
        for i in (1, 2, 3):
            self.feed(rt, b(t + i * M, 2000.0))
        self.assertEqual(br.submits, {cid: 1}); self.assertEqual(rt.state["cids"], [cid])
        self.assertTrue(all("G11" in p["closed_gates"] for p in self.decisions(rt, "entry_blocked")))
        br.resolve(cid, "FILLED"); br.fault = None
        self.feed(rt, b(t + 4 * M, 2000.0))
        self.assertEqual(rt.state["intents"][cid]["status"], "FILLED"); self.assertEqual(rt.state["position"]["cid"], cid)
        self.assertNotIn("G11", rt.closed_gates())

    def test_13b_unknown_unresolved_halts(self):
        br = PaperBroker(fault=lambda cid: "timeout"); rt = self.rt(broker=br); t = self.warm(rt, T0 + 8 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0))
        for i in range(1, 8):
            self.feed(rt, b(t + i * M, 2000.0))
        self.assertTrue(any(h["gate"] == "G11" for h in rt.active_halts().values()))
        self.assertEqual(sum(br.submits.values()), 1)

    # 14. R-3 clear_halt approvals in the hash chain
    def test_14_clear_halt_approval(self):
        self.halts = True                                              # flag=true variant (original behaviour)
        rt = self.rt(); t = self.warm(rt, T0 + 9 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.feed(rt, b(t + M, 1650.0))
        dd = [k for k, h in rt.active_halts().items() if h["gate"] == "G6"][0]
        g4 = [k for k, h in rt.active_halts().items() if h["gate"] == "G4"][0]
        rt.on_http_status(451)
        ap = {"A-risk": {"approver": "risk", "reason": "review", "halt_id": dd},
              "A-own": {"approver": "owner", "reason": "owner reviewed DD 4% halt", "halt_id": dd},
              "A-day": {"approver": "owner", "reason": "x", "halt_id": g4},
              "A-451": {"approver": "owner", "reason": "x", "halt_id": "G5:http451"},
              "A-bad": {"approver": "owner", "halt_id": dd}}
        json.dump(ap, open(rt.approvals_path, "w"))
        for bad in (None, "", "nope", "A-bad", "A-risk", "A-day", "A-451"):
            with self.assertRaises(ApprovalRefused, msg=bad):
                rt.clear_halt(bad)
        self.assertIn(dd, rt.active_halts())
        self.clock.advance(5)
        self.assertTrue(rt.clear_halt("A-own"))
        self.assertNotIn(dd, rt.active_halts())
        rec = rt.j.events("APPROVAL")[-1][2]
        self.assertEqual((rec["approver"], rec["halt_id"], rec["reason"]), ("owner", dd, "owner reviewed DD 4% halt"))
        self.assertEqual(rec["ts_utc"], iso_utc(self.clock.now())); self.assertTrue(rec["ts_utc"].endswith("Z"))
        with self.assertRaises(ApprovalRefused):
            rt.clear_halt("A-own")                                   # single use
        self.assert_chain(rt)
        del rt
        rt = self.rt(); self.assertNotIn(dd, rt.active_halts()); self.assertIn("G5:http451", rt.active_halts())

    # 15. data validation: duplicate rows dropped; >1% dup day = DATA BLOCKED, G3 closed
    def test_15_dedup_and_data_blocked(self):
        d0, d1, d2 = T0 // 86400, T0 // 86400 + 1, T0 // 86400 + 2
        def day(dn, dups):
            rows = [b(dn * 86400 + 1 * H + i * M, 2000.0) for i in range(100)]
            for k in dups:
                rows.insert(k + 1, dict(rows[k]))
            return rows
        sig_t = {d0 * 86400 + 1 * H + 10 * M, d1 * 86400 + 1 * H + 10 * M, d2 * 86400 + 1 * H + 10 * M}
        rt = self.rt(signal=lambda bar, r: "LONG" if bar["open_time"] in sig_t else ("EXIT" if bar["open_time"] - M in sig_t else None))
        src = ReplaySource({d0: day(d0, [10]), d1: day(d1, [3, 10]), d2: day(d2, [])})
        self.clock.set(T0 + 1 * H)
        rt.run_replay(src)
        self.assertEqual(src.loaded_days, [d0, d1, d2])
        vals = self.decisions(rt, "data_validation")
        self.assertEqual([(v["day"], v["dups"]) for v in vals], [(str(d0), 1), (str(d1), 2), (str(d2), 0)])
        self.assertEqual(rt.state["blocked_days"], [str(d1)])          # 2/102 = 1.96% > 1%; 1/101 = 0.99% ok
        opens = self.fills(rt, "open")
        self.assertEqual(len(opens), 2)                                # day0 and day2; none on blocked day1
        blocked = self.decisions(rt, "entry_blocked")
        self.assertTrue(any("G3" in p["closed_gates"] for p in blocked))
        bars = [p["open_time"] for _, _, p in rt.j.events("BAR")]
        self.assertEqual(len(bars), len(set(bars))); self.assertEqual(len(bars), 300)
        self.assertEqual(len(set(rt.state["cids"])), len(rt.state["cids"]))
        self.assertNotIn("duplicate_signal", [p["kind"] for _, _, p in rt.j.events("ANOMALY")])


class TestInvariants(Base):
    def test_live_source_and_live_mode_refused(self):
        with self.assertRaises(ModeRefused):
            LiveSource()
        for m in ("LIVE_DISABLED", "TESTNET"):
            with self.assertRaises(RefuseStart):                  # shipped owner flags false -> refused first
                Runtime(self.d, self.clock, mode=m)               # (all-true flags -> ModeRefused: test_owner_flags F1)

    def test_default_symbol_eth_and_btc_infeasible(self):
        rt = Runtime(self.d, self.clock); self.assertEqual(rt.symbol, "ETHUSDT")
        self.assertEqual(rt.edge, 0.0)
        sz = size_from_equity(100.0, 50000.0, "BTCUSDT", rt.risk_cfg, rt.cfg, 1.0)
        self.assertEqual(sz["status"], "INFEASIBLE")
        rt2 = Runtime(tempfile.mkdtemp(dir=self.d), self.clock, symbol="BTCUSDT", engineering_edge_factor=1.0)
        self.assertIn("G8", rt2.closed_gates())

    def test_sizing_window(self):
        rt = Runtime(self.d, self.clock)
        sz = size_from_equity(100.0, 2000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0)
        self.assertEqual((sz["status"], sz["qty"], sz["notional"]), ("OK", 0.012, 24.0))
        self.assertAlmostEqual(sz["n_pre_edge"], 25.6, 9)
        for px in (1000.0, 1500.0, 2000.0, 2560.0, 3333.0):
            s = size_from_equity(1000.0, px, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0)
            self.assertTrue(s["status"] == "SKIP" or 20 <= s["notional"] <= 25.6, s)
        self.assertEqual(size_from_equity(100.0, 2000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 0.0)["status"], "SKIP")
        s = size_from_equity(100.0, 12000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0)   # 0.002*12000 = 24; 0.001 -> 12
        self.assertEqual(s["status"], "OK")
        s = size_from_equity(100.0, 13000.0, "ETHUSDT", rt.risk_cfg, rt.cfg, 1.0)   # 0.001*13000 = 13 < 20
        self.assertEqual((s["status"], s["reason"]), ("SKIP", "notional_below_min_never_round_up"))

    def test_default_edge_zero_skips(self):
        rt = Runtime(self.d, self.clock, signal=lambda bar, r: "LONG"); t = self.warm(rt, T0 + 2 * H)
        self.feed(rt, b(t, 2000.0)); self.assertEqual(self.fills(rt), [])
        self.assertEqual(self.decisions(rt, "skip")[-1]["sizing"]["reason"], "edge_factor_0")

    def _locked_copy(self, path, mutate=None, bad_sha=False):
        d = tempfile.mkdtemp(dir=self.d); p = os.path.join(d, os.path.basename(path))
        cfg = json.load(open(path)); mutate and mutate(cfg)
        raw = json.dumps(cfg).encode(); open(p, "wb").write(raw)
        import hashlib
        open(p + ".sha256", "w").write("0" * 64 if bad_sha else hashlib.sha256(raw).hexdigest())
        return p

    def test_locked_configs(self):
        for kw in ("risk_config", "runtime_config", "strategy_config"):
            src = {"risk_config": RISK_CONFIG, "runtime_config": RUNTIME_CONFIG, "strategy_config": STRATEGY_CONFIG}[kw]
            with self.assertRaises(RefuseStart, msg=kw):
                Runtime(tempfile.mkdtemp(dir=self.d), self.clock, **{kw: self._locked_copy(src, bad_sha=True)})
        lev = self._locked_copy(RISK_CONFIG, lambda c: c.update(max_leverage=2))
        with self.assertRaises(RefuseStart):
            Runtime(tempfile.mkdtemp(dir=self.d), self.clock, risk_config=lev)
        self.assertEqual(load_locked(RISK_CONFIG)["max_notional_usd"], 25.6)
        st = load_locked(STRATEGY_CONFIG)
        self.assertEqual((st["entry_start_utc"], st["entry_end_utc"], st["flat_by_utc"]), ("01:00", "22:55", "23:55"))

    def test_g2_window_from_config(self):
        sc = self._locked_copy(STRATEGY_CONFIG, lambda c: c.update(entry_start_utc="05:00"))
        rt = Runtime(self.d, self.clock, strategy_config=sc, engineering_edge_factor=1.0)
        t = self.warm(rt, T0 + 2 * H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        self.feed(rt, b(t, 2000.0)); self.assertEqual(self.fills(rt), [])
        self.assertIn("G2", self.decisions(rt, "entry_blocked")[0]["closed_gates"])
        self.clock.set(T0 + 0 * H + 59 * M); rt.ready = True
        self.assertIn("G2", Runtime(tempfile.mkdtemp(dir=self.d), self.clock).closed_gates())
        self.clock.set(T0 + 1 * H); self.assertNotIn("G2", Runtime(tempfile.mkdtemp(dir=self.d), self.clock).closed_gates())
        self.clock.set(T0 + 22 * H + 56 * M); self.assertIn("G2", Runtime(tempfile.mkdtemp(dir=self.d), self.clock).closed_gates())

    def test_http_451_terminal(self):
        rt = self.rt(); rt.on_http_status(451); rt.on_http_status(451)
        self.assertIn("G5", rt.closed_gates()); self.assertEqual(len(rt.j.events("HALT")), 1)

    def test_journal_tamper_seq_gap_snapshot_halt(self):
        for mode in ("tamper", "gap", "snapshot"):
            d = tempfile.mkdtemp(dir=self.d)
            rt = Runtime(d, self.clock, engineering_edge_factor=1.0); t = self.warm(rt, T0 + 3 * H)
            path = rt.j.path; del rt
            db = sqlite3.connect(path)
            if mode == "tamper":
                db.execute("UPDATE chain SET payload=? WHERE seq=1", (json.dumps({"equity": 1000.0, "mode": "PAPER", "symbol": "ETHUSDT"}),))
            elif mode == "gap":
                db.execute("DELETE FROM chain WHERE seq=2")
            else:
                pass
            db.commit(); db.close()
            if mode == "snapshot":
                s = json.load(open(path + ".snapshot.json")); s["state"]["wallet"] = 101.0
                open(path + ".snapshot.json", "w").write(json.dumps(s))
            rt = Runtime(d, self.clock, engineering_edge_factor=1.0, signal=lambda bar, r: "LONG")
            self.assertFalse(rt.integrity[0], mode); self.assertIn("G5", rt.closed_gates(), mode)
            self.feed(rt, b(t, 2000.0)); self.assertEqual(self.fills(rt), [], mode)

    def test_journal_duplicate_event_id_noop_and_atomic_snapshot(self):
        j = ChainJournal(os.path.join(self.d, "j.sqlite"))
        self.assertEqual(j.append(T0, "ANOMALY", {"k": 1}, "e1"), 1)
        self.assertIsNone(j.append(T0, "ANOMALY", {"k": 2}, "e1"))
        self.assertEqual(j.verify(), (True, "ok"))
        j.write_snapshot(j.replay()); self.assertFalse(os.path.exists(j.snapshot_path + ".tmp"))

    def test_backoff_bounds(self):
        rng = random.Random(1)
        for n in range(12):
            x = backoff_delay(n, 1, 60, 0.2, rng); nom = min(60, 2 ** n)
            self.assertTrue(0 <= x <= 60 and 0.8 * nom - 1e-9 <= x <= 1.2 * nom + 1e-9)


if __name__ == "__main__":
    unittest.main()
