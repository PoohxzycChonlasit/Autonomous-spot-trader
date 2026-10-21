import unittest
from paperbot.config import ModeRefused, STRATEGY_TRADING_ENABLED_DEFAULT
from paperbot.signal_test import NotAStrategySignal, LABEL
from paperbot.strategy import load_strategy, StrategyRefused
from paperbot.perf import report
from paperbot.data import synthetic_bars
from paperbot.engine import run_replay
from tests.helpers import make_engine


class TestSignalStrategy(unittest.TestCase):
    def test_not_a_strategy_mode_guard(self):   # pre-registered #7
        for m in ("REPLAY", "PAPER"):
            self.assertEqual(NotAStrategySignal(m).label, "NOT_A_STRATEGY")
        for m in ("TESTNET", "LIVE_DISABLED"):
            with self.assertRaises(ModeRefused):
                NotAStrategySignal(m)
        with self.assertRaises(ValueError):
            NotAStrategySignal("LIVE")
        e, d, c = make_engine()
        run_replay(e, synthetic_bars(2, 60), c)
        r = report(e.db)
        self.assertEqual(r["label"], "ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE")
        flat = repr(r).lower()
        for w in ("pnl", "profit", "return", "sharpe", "win_rate", "cagr"):
            self.assertNotIn(w, flat)

    def test_strategy_disabled_by_default(self):   # ADDED #16 (steering)
        self.assertFalse(STRATEGY_TRADING_ENABLED_DEFAULT)
        e, d, c = make_engine(signal=None)
        run_replay(e, synthetic_bars(2, 60), c)
        kinds = {k for (k,) in e.db.q("SELECT DISTINCT kind FROM decisions")}
        self.assertEqual(kinds, {"NO_TRADE"})
        self.assertEqual(e.ex.new_order_calls, 0)
        self.assertEqual(load_strategy(LABEL, "PAPER").label, LABEL)
        for m in ("TESTNET", "LIVE_DISABLED"):
            with self.assertRaises(ModeRefused):
                load_strategy(LABEL, m)
        with self.assertRaises(StrategyRefused):
            load_strategy("momo", "REPLAY")                       # disabled by default
        with self.assertRaises(StrategyRefused):
            load_strategy("momo", "REPLAY", verdicts=[], enabled=True)      # no Validator verdict
        with self.assertRaises(StrategyRefused):
            load_strategy("momo", "REPLAY", enabled=True,
                          verdicts=[{"strategy": "momo", "role": "Risk Officer", "verdict": "PASS"}])
