"""Deterministic TEST signal. NOT_A_STRATEGY: it exists only to exercise the pipeline.
It refuses to load outside REPLAY/PAPER. Its results are never strategy evidence."""
from .config import require_sim_mode

LABEL = "NOT_A_STRATEGY"


class NotAStrategySignal:
    label = LABEL

    def __init__(self, mode, period=7, phase=3, hold_bars=5):
        self.mode = require_sim_mode(mode)
        self.period, self.phase, self.hold_bars = period, phase, hold_bars

    def decide(self, index, history, bars_held):
        """Uses only bars up to and including `index` (history). Returns ENTER/EXIT/HOLD/NONE.
        The engine executes ENTER/EXIT no earlier than bar index+1."""
        assert len(history) == 0 or history[-1] is not None
        if bars_held is None:
            return "ENTER" if index % self.period == self.phase else "NONE"
        return "EXIT" if bars_held >= self.hold_bars else "HOLD"
