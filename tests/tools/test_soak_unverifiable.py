"""Verifier never PASSes when leverage or reconcile is unverifiable (chain-valid journals appended after a run)."""
import os, unittest
from tests.tools import test_soak_replay as R
from paperbot.runtime.journal import ChainJournal
import tools.soak_verify as V

ENTRY = {"cid": "c1", "leg": "open", "side": "LONG", "qty": 0.0128, "price": 2000.0, "stop": 1980.0, "notional": 25.6,
         "stop_pct": 0.01, "fee": 0.0, "ts": 0, "day": "2026-09-27", "base_cost_info": 0.0}


class U(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self); self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)

    def add(self, *evs):
        j = ChainJournal(os.path.join(self.out, "state", "journal.sqlite"))
        for n, (k, p) in enumerate(evs):
            j.append(1790548200, k, p, event_id="t:%d" % n)
        self.assertEqual(j.verify(), (True, "ok"))

    def v(self):
        r = V.verify(self.out, min_hours=0.5); self.assertIn(r["verdict"], ("FAIL", "INCOMPLETE")); return r["failures"]

    def test_N1_entry_without_equity_never_pass(self):
        self.add(("FILL", ENTRY), ("RECONCILE", {"leg": "open", "cid": "c1", "result": "ok"}))
        self.assertTrue(any("equity missing" in x for x in self.v()))

    def test_N2_trades_without_reconcile_never_pass(self):
        self.add(("FILL", dict(ENTRY, equity=100.0)))
        self.assertTrue(any("no RECONCILE" in x for x in self.v()))

    def test_N3_both_unverifiable(self):
        self.add(("FILL", ENTRY))
        f = self.v()
        self.assertTrue(any("equity missing" in x for x in f)); self.assertTrue(any("no RECONCILE" in x for x in f))

    def test_N4_fewer_reconciles_than_fills_never_pass(self):
        self.add(("FILL", dict(ENTRY, equity=100.0)), ("RECONCILE", {"leg": "open", "cid": "c1", "result": "ok"}),
                 ("FILL", {"cid": "c1", "leg": "close", "side": "LONG", "qty": 0.0128, "price": 2000.0, "gross": 0.0,
                                    "fee": 0.0, "base_cost_info": 0.0, "day": "2026-09-27", "reason": "x"}))
        self.assertTrue(any("RECONCILE count" in x for x in self.v()))

    def test_N5_unreplayable_journal_is_fail_not_exception(self):
        self.add(("FILL", {"leg": "open"}))                                   # chain-valid but not foldable
        try:
            f = self.v()
        except Exception as e:                                               # noqa: BLE001
            self.fail("verifier raised %r instead of returning FAIL" % e)
        self.assertTrue(any("replay" in x for x in f), f)


if __name__ == "__main__":
    unittest.main()
