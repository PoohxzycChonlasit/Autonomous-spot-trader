import hashlib, os, random, socket, subprocess, sys, tempfile, unittest
from unittest import mock
from decimal import Decimal as D
from paperbot import perf
from paperbot.data import synthetic_bars, Bar, write_csv
from paperbot.engine import run_replay
from tests.helpers import make_engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def blocked(*a, **k):
    raise OSError("network disabled in test")


class TestReplay(unittest.TestCase):
    def test_no_network(self):   # pre-registered #9
        with mock.patch.object(socket, "socket", blocked), mock.patch.object(socket, "create_connection", blocked), \
                mock.patch.object(socket, "getaddrinfo", blocked):
            e, d, c = make_engine()
            run_replay(e, synthetic_bars(3, 300), c)
            self.assertGreater(e.db.q("SELECT COUNT(*) FROM fills")[0][0], 10)

    def test_deterministic_db_hash(self):   # pre-registered #12 + ADDED timestamp check
        bars = synthetic_bars(21, 250, shocks={100: -0.03})
        hs, ts = [], []
        for _ in range(2):
            e, d, c = make_engine(); run_replay(e, bars, c)
            ts.append(e.db.q("SELECT ts, bar_ts FROM decisions ORDER BY seq")); e.close()
            hs.append(sha(os.path.join(d, "run.sqlite")))
        self.assertEqual(hs[0], hs[1])
        self.assertEqual(ts[0], ts[1])
        self.assertGreater(len(ts[0]), 250)                       # per-bar + trade rows
        self.assertTrue(all(t == b + 60 for t, b in ts[0]))          # injected clock = bar close
        self.assertEqual(len({t for t, _ in ts[0]}), 250)          # one distinct clock value per bar

    def test_no_lookahead(self):   # ADDED (Validator)
        t = 120
        a = synthetic_bars(8, 250)
        tail = synthetic_bars(999, 129, start_ts=a[0].ts, start_price=str(a[t].close), start_index=t + 1)
        b = a[:t + 1] + tail
        self.assertEqual(len(b), 250); self.assertNotEqual(a, b)
        out = []
        for bars in (a, b):
            e, d, c = make_engine(); run_replay(e, bars, c)
            out.append([e.db.q("SELECT ts,bar_ts,bar_index,kind,detail FROM decisions WHERE bar_index<=?", (t,)),
                        e.db.q("SELECT * FROM fills WHERE bar_index<=?", (t,)),
                        e.db.q("SELECT * FROM perf WHERE bar_index<=?", (t,)),
                        e.db.q("SELECT * FROM intents WHERE exec_index<=?", (t,))])
            for s, x in e.db.q("SELECT signal_index, exec_index FROM intents WHERE intent_id LIKE 'ENTER-%' "
                               "OR intent_id LIKE 'EXIT-SIGNAL-%'"):
                self.assertGreaterEqual(x, s + 1)
        self.assertEqual(repr(out[0]).encode(), repr(out[1]).encode())
        self.assertGreater(len(out[0][1]), 0)

    def test_baselines_preregistered(self):   # pre-registered #10
        bars = synthetic_bars(3, 400)
        p = os.path.join(tempfile.mkdtemp(), "prereg.json")
        real = perf.simulate
        def guarded(*a, **k):
            self.assertTrue(os.path.exists(p), "prereg not written before computation")
            return real(*a, **k)
        with mock.patch.object(perf, "simulate", guarded):
            r = perf.run_baselines(bars, p, seeds=range(50))
        self.assertEqual(r["prereg_sha256"], sha(p))
        self.assertEqual(r["cash"], "0")
        self.assertIn("buy_and_hold_net", r)
        self.assertEqual(r["label"], perf.LABEL)
        # identical cost model: a zero-move bar series loses exactly fees + slippage
        flat = [Bar(1_700_000_000 + 60 * i, D(100), D(100), D(100), D(100), D(1)) for i in range(30)]
        pn = perf.simulate(flat, [0], hold=3, notional=D("21.70"))
        buy, sell = D("100.20"), D("99.80"); q = D("21.70") / buy
        self.assertEqual(pn[0], (sell - buy) * q - (buy + sell) * q * D("0.0030") / 2)

    def test_multi_seed_random_entry_baseline(self):   # ADDED (Validator): 1000 seeds, machinery only
        bars = synthetic_bars(3, 500)
        p = os.path.join(tempfile.mkdtemp(), "prereg.json")
        r1 = perf.run_baselines(bars, p, seeds=range(1000))
        r2 = perf.run_baselines(bars, p, seeds=range(1000))
        self.assertEqual(r1, r2)
        self.assertEqual(r1["random_entry"]["seeds"], 1000)
        lo, mid, hi = (D(r1["random_entry"][k]) for k in ("p05", "p50", "p95"))
        self.assertLessEqual(lo, mid); self.assertLessEqual(mid, hi)
        self.assertTrue(0 <= r1["not_a_strategy_percentile_in_random"] <= 100)
        self.assertIn("not performance", r1["note"])
        self.assertAlmostEqual(perf.percentile_rank(50, list(range(100))), 51.0)
        print("\n[ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE] random-entry 1000 seeds p05/p50/p95 = %s/%s/%s; "
              "NOT_A_STRATEGY percentile = %.1f (machinery check only)"
              % (lo.quantize(D('0.0001')), mid.quantize(D('0.0001')), hi.quantize(D('0.0001')),
                 r1["not_a_strategy_percentile_in_random"]), file=sys.stderr)

    def test_unattended_full_replay(self):   # ADDED: trade, no-trade and halt decisions all recorded
        bars = synthetic_bars(7, 400, shocks={200: -0.03})
        bars = bars[:350] + bars[351:]                   # missing bar -> fail-closed halt
        e, d, c = make_engine(); run_replay(e, bars, c)
        kinds = {k for (k,) in e.db.q("SELECT DISTINCT kind FROM decisions")}
        for k in ("TRADE", "NO_TRADE", "HALT", "HALTED_SKIP", "SIGNAL_ENTER"):
            self.assertIn(k, kinds)
        self.assertEqual(e.db.q("SELECT reason FROM halts"), [("DATA_MISSING_BAR",)])
        self.assertEqual(e.db.q("SELECT COUNT(*) FROM perf")[0][0], 350)
        r = perf.report(e.db)
        self.assertEqual(r["halts"], ["DATA_MISSING_BAR"])

    def test_cli_replay_subprocess(self):   # ADDED: CLI runs unattended on a user CSV
        d = tempfile.mkdtemp(); csvp = os.path.join(d, "bars.csv")
        write_csv(csvp, synthetic_bars(5, 120))
        p = subprocess.run([sys.executable, "-m", "paperbot", "--mode", "REPLAY", "--data", csvp, "--db",
                            os.path.join(d, "r.sqlite"), "--state-dir", os.path.join(d, "s"), "--signal", "NOT_A_STRATEGY"],
                           cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE", p.stdout)
        p = subprocess.run([sys.executable, "-m", "paperbot", "--mode", "TESTNET", "--db", "x", "--state-dir", d],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(p.returncode, 0)
