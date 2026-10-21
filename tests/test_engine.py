import os, sqlite3, time, unittest
from decimal import Decimal as D
from paperbot import risk
from paperbot.core import lifecycle_v4 as L4
from paperbot.core import virtual_ledger_r3 as R3
from paperbot.data import synthetic_bars
from paperbot.engine import Engine, run_replay
from paperbot.sim_broker import SimExchange, stop_plus_slippage_floor
from tests.helpers import make_engine


def open_position(e, px=60000, iid="ENTER-T"):
    ap = risk.approve(e.ledger, "BTCUSDT", px)
    e.ledger.register(ap, L4.client_order_id(iid, "BTCUSDT", "BUY", ap["qty"], ap["entry"]))
    fills = e.submit(iid, "BUY", ap["qty"], ap["entry"], 0)
    return ap, fills


class TestEngine(unittest.TestCase):
    def test_filled_then_same_intent_resubmit_no_send(self):   # pre-registered #2
        e, d, c = make_engine()
        ap, fills = open_position(e)
        self.assertEqual(len(fills), 1)
        self.assertEqual(e.ex.new_order_calls, 1)
        self.assertEqual(e.submit("ENTER-T", "BUY", ap["qty"], ap["entry"], 0), [])     # re-send after fill
        cid, r = e.om.place("ENTER-T", "BUY" and "BTCUSDT", "BUY", ap["qty"], ap["entry"])   # v4 layer too
        self.assertEqual(r["state"], "FILLED")
        self.assertEqual(e.ex.new_order_calls, 1)
        self.assertEqual(e.db.q("SELECT kind FROM decisions WHERE kind='DEDUPE_NO_SEND'"), [("DEDUPE_NO_SEND",)])
        self.assertEqual(D(e.ledger.positions["BTCUSDT"]["qty"]), ap["qty"])          # not doubled
        # the venue model itself WOULD accept the reused cid after a fill, so the dedupe is load-bearing
        ex = SimExchange(); ex.new_order(cid, "BTCUSDT", "BUY", ap["qty"], ap["entry"]); ex.fill(cid, ap["qty"])
        self.assertEqual(ex.new_order(cid, "BTCUSDT", "BUY", ap["qty"], ap["entry"])["status"], "NEW")

    def test_multi_exit_cumulative_loss(self):   # pre-registered #3
        e, d, c = make_engine()
        ap, _ = open_position(e)
        q = ap["qty"] / 3
        fills = e.exit(D("58884.77"), "TEST", 1, parts=[q, q, q])
        self.assertEqual(len(fills), 3)
        cums = [D(t["cum_pnl"]) for t in e.ledger.trades]
        self.assertGreater(cums[1], D("-0.50"))          # not crossed after fill 2
        self.assertLess(cums[2], D("-0.50"))             # crossed on fill 3
        self.assertTrue(e.halted)
        self.assertEqual(len(e.db.q("SELECT * FROM halts")), 1)
        n = e.ex.new_order_calls
        self.assertEqual(e.submit("NEW-1", "BUY", ap["qty"], ap["entry"], 2), [])
        with self.assertRaises(R3.LedgerHalted):
            risk.approve(e.ledger, "BTCUSDT", 60000)
        self.assertEqual(e.ex.new_order_calls, n)
        self.assertEqual(len(e.db.q("SELECT * FROM intents")), 2)

    def test_sell_worse_than_stop_plus_slip_logs_anomaly(self):   # pre-registered #4 (audit 159)
        e, d, c = make_engine()
        ap, _ = open_position(e)
        e.exit(ap["stop"], "STOP", 1)                    # normal stop fill == floor: no anomaly
        self.assertEqual(e.db.q("SELECT COUNT(*) FROM anomalies")[0][0], 0)
        e2, d2, c2 = make_engine()
        ap, _ = open_position(e2)
        e2.exit(ap["stop"] * D("0.99"), "STOP", 1)        # gap through stop
        rows = e2.db.q("SELECT kind, detail FROM anomalies")
        self.assertEqual(rows[0][0], "SELL_WORSE_THAN_STOP_PLUS_SLIPPAGE")
        self.assertIn(str(stop_plus_slippage_floor(ap["stop"])), rows[0][1])
        # end-to-end via bars: entry at bar 4, gap-down open at bar 6
        e3, d3, c3 = make_engine()
        run_replay(e3, synthetic_bars(5, 12, shocks={6: -0.03}), c3)
        self.assertEqual(e3.db.q("SELECT kind FROM anomalies"), [("SELL_WORSE_THAN_STOP_PLUS_SLIPPAGE",)])

    def test_crash_recovery(self):   # pre-registered #6
        e, d, c = make_engine()
        open_position(e)
        e.exit(D("60500"), "SIGNAL", 1)                  # a completed round trip first
        ap = risk.approve(e.ledger, "BTCUSDT", 60100)
        e.ledger.register(ap, L4.client_order_id("ENTER-X", "BTCUSDT", "BUY", ap["qty"], ap["entry"]))
        e.ex.drop_ack = True                             # accepted by venue, ack lost -> crash before fill
        self.assertEqual(e.submit("ENTER-X", "BUY", ap["qty"], ap["entry"], 2), [])
        e.close()                                        # "kill"
        e2 = Engine("REPLAY", os.path.join(d, "run.sqlite"), os.path.join(d, "state"), c, exchange=SimExchange())
        cid = L4.client_order_id("ENTER-X", "BTCUSDT", "BUY", ap["qty"], ap["entry"])
        self.assertEqual(e2.om.j[cid]["state"], "UNKNOWN_HOLD")
        self.assertTrue(e2.halted)
        self.assertEqual(e2.submit("ENTER-X", "BUY", ap["qty"], ap["entry"], 2), [])
        with self.assertRaises(RuntimeError):
            e2.om.place("ENTER-X", "BTCUSDT", "BUY", ap["qty"], ap["entry"])
        self.assertEqual(e2.ex.new_order_calls, 0)
        e2.close()
        e3 = Engine("REPLAY", os.path.join(d, "run.sqlite"), os.path.join(d, "state"), c, exchange=SimExchange())
        self.assertTrue(e3.halted)                       # persisted halt survives
        fresh = R3.VirtualLedger(os.path.join(d, "replayed.json"))
        fresh.reconcile(e3.om.j)
        a, b = fresh.mark({"BTCUSDT": 60000}), e3.ledger.mark({"BTCUSDT": 60000})
        for k in ("cash", "realized", "fees", "equity"):
            self.assertEqual(a[k], b[k], k)

    def test_restart_mid_replay_matches_single_run(self):   # ADDED recovery check
        bars = synthetic_bars(11, 120)
        e, d, c = make_engine(); run_replay(e, bars, c)
        one = [e.db.q("SELECT ts,bar_ts,bar_index,kind,detail FROM decisions"), e.db.q("SELECT * FROM fills"),
               e.db.q("SELECT * FROM perf")]
        f, d2, c2 = make_engine(); run_replay(f, bars[:57], c2); f.close()
        from paperbot.signal_test import NotAStrategySignal
        g = Engine("REPLAY", os.path.join(d2, "run.sqlite"), os.path.join(d2, "state"), c2,
                   signal=NotAStrategySignal("REPLAY"), exchange=SimExchange())
        run_replay(g, bars[57:], c2)
        two = [g.db.q("SELECT ts,bar_ts,bar_index,kind,detail FROM decisions"), g.db.q("SELECT * FROM fills"),
               g.db.q("SELECT * FROM perf")]
        self.assertEqual(one, two)

    def test_unauthorized_halt_clear_fails(self):   # ADDED (Risk)
        d0 = __import__("tempfile").mkdtemp()
        adb = os.path.join(d0, "approvals.sqlite")
        con = sqlite3.connect(adb)
        con.execute("CREATE TABLE risk_approvals(id INTEGER PRIMARY KEY, task_id TEXT, role TEXT, ts REAL, "
                    "halt_id TEXT, halt_reason TEXT, scope TEXT)")
        con.commit(); con.close()
        e, d, c = make_engine(approvals_db=adb)
        b = synthetic_bars(1, 3)
        run_replay(e, [b[0], b[2]], c)                   # missing bar -> DATA halt
        self.assertTrue(e.halted)
        reason, hid, hat = e.om.halt_reason, e.om.halt_id, e.om.halted_at
        rows = [(1, "M-PAPER-001", "Executor", hat + 1, hid, reason, "clear_halt"),      # wrong role
                (2, "M-PAPER-001", "Risk Officer", hat + 1, "other", reason, "clear_halt"),  # wrong halt
                (3, "M-PAPER-001", "Risk Officer", hat - 10, hid, reason, "clear_halt"),  # predates halt
                (4, "OTHER", "Risk Officer", hat + 1, hid, reason, "clear_halt"),        # wrong task
                (5, "M-PAPER-001", "Risk Officer", hat + 1, hid, reason, "clear_halt")]  # valid
        con = sqlite3.connect(adb); con.executemany("INSERT INTO risk_approvals VALUES(?,?,?,?,?,?,?)", rows)
        con.commit(); con.close()
        for aid in (None, "5", 99, 1, 2, 3, 4):
            with self.assertRaises(PermissionError, msg=aid):
                e.clear_halt(aid)
            self.assertTrue(e.halted)
        e.clear_halt(5)
        self.assertFalse(e.halted)
        e.om._halt(reason); e.om.halt_id = hid      # same halt id again: approval cannot be reused
        with self.assertRaises(PermissionError):
            e.clear_halt(5)

    def test_engine_fails_closed_on_bad_data(self):   # ADDED data ordering checks at engine level
        b = synthetic_bars(4, 10)
        cases = {"DATA_DUPLICATE_TS": b[:5] + [b[4]] + b[5:], "DATA_OUT_OF_ORDER": b[:5] + [b[2]] + b[5:],
                 "DATA_MISSING_BAR": b[:5] + b[6:], "DATA_BAD_OHLC": b[:5] + [b[5]._replace(high=b[5].low - 1)] + b[6:]}
        for reason, bars in cases.items():
            e, d, c = make_engine()
            run_replay(e, bars, c)
            self.assertTrue(e.halted)
            self.assertEqual(e.db.q("SELECT reason FROM halts"), [(reason,)])
        e, d, c = make_engine()
        c.set(b[0].ts + 60 * 4); e.on_bar(b[0])           # stale
        self.assertEqual(e.db.q("SELECT reason FROM halts"), [("DATA_STALE",)])

    def test_modes_refused(self):
        from paperbot.config import ModeRefused
        for m in ("TESTNET", "LIVE_DISABLED"):
            with self.assertRaises(ModeRefused):
                make_engine(signal=None) if False else Engine(m, ":memory:", "/tmp/x", None)
