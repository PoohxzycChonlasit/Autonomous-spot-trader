"""Soak piece 5: tools/soak_verify.py offline verdict. Detects heartbeat gap >120 s, pid change, broken sha chain;
checks limits from the journal; 0 network; wording limited; ENGINEERING_TEST + UNVALIDATED_SIGNAL, edge=1."""
import importlib, importlib.util, json, os, shutil, tempfile, unittest
from tests.tools import test_soak_replay as R   # helpers only (setUp/run_), not its tests


def mod():
    return importlib.import_module("tools.soak_verify") if importlib.util.find_spec("tools.soak_verify") else None


class V(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self); self.v = mod(); self.assertIsNotNone(self.v, "tools.soak_verify missing")
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        self.hbp = os.path.join(self.out, "soak_heartbeat.jsonl")

    def verdict(self):
        return self.v.verify(self.out, min_hours=0.5)

    def rechain(self, objs):
        from tools.soak_heartbeat import GENESIS, line_sha, canonical
        prev = GENESIS
        for n, o in enumerate(objs, 1):
            o["seq"], o["prev_sha256"] = n, prev; o.pop("sha256", None); o["sha256"] = line_sha(o); prev = o["sha256"]
        open(self.hbp, "w").write("".join(canonical(o) + "\n" for o in objs))

    def hb(self):
        return [json.loads(x) for x in open(self.hbp)]

    def test_V0_clean_run_passes_with_exact_wording(self):
        r = self.verdict()
        self.assertEqual(r["verdict"], "PASS", r["failures"])
        self.assertEqual(r["statement"], "runtime ran replay 24h wall-clock once on this machine")
        self.assertEqual((r["label"], r["signal_status"], r["engineering_edge_factor"]), ("ENGINEERING_TEST", "UNVALIDATED_SIGNAL", 1.0))
        self.assertEqual(r["network_attempts"], 0); self.assertTrue(r["checks"]["live_mode_refused"])
        self.assertLessEqual(r["max_heartbeat_interval_s"], 61); self.assertEqual(r["missed_heartbeat_gaps"], 0)
        for bad in ("24/7", "live-feed capab", "live capab", "edge"):
            self.assertNotIn(bad, r["statement"])

    def test_V1_heartbeat_gap_over_120s(self):
        o = self.hb(); del o[5:8]; self.rechain(o)                       # 4 x 60 s = 240 s gap, chain still valid
        r = self.verdict()
        self.assertEqual(r["verdict"], "FAIL"); self.assertEqual(r["missed_heartbeat_gaps"], 1)
        self.assertTrue(any("heartbeat gap" in f for f in r["failures"]), r["failures"])
        self.assertNotIn("statement", r)

    def test_V2_pid_change(self):
        o = self.hb(); o[10]["pid"] = o[10]["pid"] + 1; self.rechain(o)
        r = self.verdict(); self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("pid" in f for f in r["failures"]), r["failures"])

    def test_V3_broken_sha_chain(self):
        lines = open(self.hbp).read().splitlines(); o = json.loads(lines[3]); o["equity"] = 1.0
        lines[3] = json.dumps(o); open(self.hbp, "w").write("\n".join(lines) + "\n")
        r = self.verdict(); self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("sha chain" in f for f in r["failures"]), r["failures"])

    def test_V4_limits_from_journal(self):
        ok = {"notional": 25.6, "stop_pct": 0.01, "qty": 0.0128, "price": 2000.0, "leg": "open", "equity": 100.0}
        self.assertEqual(self.v.check_limits([("FILL", ok), ("FILL", {"leg": "close"})], "ETHUSDT"), [])
        cases = {"notional": dict(ok, notional=27.0), "stop": dict(ok, stop_pct=0.017),
                 "risk": dict(ok, qty=0.026, notional=25.6, price=2000.0), "leverage": dict(ok, equity=20.0)}
        for name, p in cases.items():
            self.assertTrue(any(name in f for f in self.v.check_limits([("FILL", p)], "ETHUSDT")), name)
        self.assertTrue(any("single" in f for f in self.v.check_limits([("FILL", ok), ("FILL", ok)], "ETHUSDT")))
        self.assertTrue(any("symbol" in f for f in self.v.check_limits([], "BTCUSDT")))

    def test_V5_network_attempts_fail(self):
        p = os.path.join(self.out, "END.json"); e = json.load(open(p)); e["network_attempts"] = 1; json.dump(e, open(p, "w"))
        r = self.verdict(); self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("network" in f for f in r["failures"]))

    def test_V6_short_run_fails(self):
        r = self.v.verify(self.out, min_hours=24); self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("wall-clock" in f for f in r["failures"]))

    def test_V7_journal_tamper_and_manifest_change(self):
        import sqlite3
        db = sqlite3.connect(os.path.join(self.out, "state", "journal.sqlite"))
        db.execute("UPDATE chain SET payload=replace(payload,'REPLAY','PAPER') WHERE seq=1"); db.commit(); db.close()
        p = os.path.join(self.out, "END.json"); e = json.load(open(p)); k = next(iter(e["manifest_after"]))
        e["manifest_after"][k] = "0" * 64; json.dump(e, open(p, "w"))
        f = self.verdict()["failures"]
        self.assertTrue(any("journal chain" in x for x in f), f); self.assertTrue(any("manifest" in x for x in f), f)
