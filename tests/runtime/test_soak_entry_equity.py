"""Open issue 1 (equity on entry FILL) - runtime side and verifier side."""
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


class TestIssue1EntryEquity(Trade):
    def test_I1a_open_fill_carries_equity_and_notional(self):
        rt, eq0 = self.trade()
        o = [p for p in self.evs(rt, "FILL") if p["leg"] == "open"][0]
        self.assertAlmostEqual(o.get("equity") or 0.0, eq0, 12)
        self.assertAlmostEqual(o["notional"], o["qty"] * o["price"], 9)
        self.assertLessEqual(o["notional"], o["equity"])

    def test_I1b_verifier_fails_entry_without_equity(self):
        p = dict(OK); p.pop("equity")
        self.assertTrue(any("equity missing" in f for f in V.check_limits([("FILL", p)], "ETHUSDT")))
        self.assertTrue(any("leverage" in f for f in V.check_limits([("FILL", dict(OK, equity=20.0))], "ETHUSDT")))
        self.assertEqual(V.check_limits([("FILL", OK)], "ETHUSDT"), [])


if __name__ == "__main__":
    unittest.main()
