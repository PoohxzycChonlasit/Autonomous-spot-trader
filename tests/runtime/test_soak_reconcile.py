"""Open issue 2 (RECONCILE events) - runtime side and verifier side."""
import os, unittest
from tests.runtime import test_soak_runtime as S
from paperbot.runtime.runtime import Runtime, PaperBroker
import tools.soak_verify as V

OK = {"leg": "open", "notional": 25.6, "stop_pct": 0.01, "qty": 0.0128, "price": 2000.0, "equity": 100.0}


class Trade(S.Base):
    def trade(self, broker=None):
        rt = Runtime(os.path.join(self.d, "s"), self.clock, engineering_edge_factor=1.0, broker=broker or PaperBroker(),
                     soak=True,               # entry equity / RECONCILE are soak-only audit records (golden test C)
                     runtime_config=S.cfg_copy(self.d, funding_source="assumed_replay", unknown_order_terminal=True))
        t = self.warm(rt, S.T0 + S.H)
        rt.signal = lambda bar, r: "LONG" if bar["open_time"] == t else None
        eq0 = rt.equity()
        self.feed(rt, S.b(t, 2000.0)); self.feed(rt, S.b(t + S.M, 1970.0))            # stop at 1980 -> close
        return rt, eq0

    def evs(self, rt, k):
        return [p for _, _, p in rt.j.events(k)]


class TestIssue2Reconcile(Trade):
    def test_I2a_reconcile_ok_per_fill(self):
        rt, _ = self.trade()
        r = self.evs(rt, "RECONCILE")
        self.assertEqual([(x["leg"], x["result"]) for x in r], [("open", "ok"), ("close", "ok")])

    def test_I2b_mismatch_recorded_and_halts(self):
        class Lying(PaperBroker):
            def query(self, cid):
                o = super().query(cid)
                return dict(o, price=o["price"] + 5) if o else o
        rt, _ = self.trade(Lying())
        r = self.evs(rt, "RECONCILE")
        self.assertEqual([x["result"] for x in r][:1], ["mismatch"])
        self.assertIn("G5", {h["gate"] for h in rt.active_halts().values()})

    def test_I2c_verifier_counts_mismatch_and_requires_reconcile(self):
        self.assertTrue(hasattr(V, "check_reconcile"), "verifier has no check_reconcile")
        f = V.check_reconcile([("FILL", OK), ("RECONCILE", {"result": "ok"}), ("RECONCILE", {"result": "mismatch"})])
        self.assertTrue(any("reconcile mismatch: 1" in x for x in f), f)
        f = V.check_reconcile([("FILL", OK), ("FILL", {"leg": "close"})])
        self.assertTrue(any("no RECONCILE" in x for x in f), f)
        self.assertEqual(V.check_reconcile([("FILL", OK), ("RECONCILE", {"result": "ok"}), ("FILL", {"leg": "close"}),
                                            ("RECONCILE", {"result": "ok"})]), [])
        self.assertEqual(V.check_reconcile([]), [])                                  # no trades -> nothing to reconcile


if __name__ == "__main__":
    unittest.main()
