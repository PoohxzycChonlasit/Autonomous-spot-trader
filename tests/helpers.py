import os, tempfile
from paperbot.clock import ManualClock
from paperbot.engine import Engine
from paperbot.signal_test import NotAStrategySignal


def make_engine(d=None, signal=True, clock=None, **kw):
    d = d or tempfile.mkdtemp(prefix="paperbot-test-")
    clock = clock or ManualClock(1_700_000_000)
    sig = NotAStrategySignal("REPLAY") if signal is True else signal
    return Engine("REPLAY", os.path.join(d, "run.sqlite"), os.path.join(d, "state"), clock, signal=sig, **kw), d, clock
