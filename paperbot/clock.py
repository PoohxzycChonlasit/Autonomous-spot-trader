"""Injected clock. Core code never reads the wall clock; callers supply a Clock."""


class Clock:
    def now(self):
        raise NotImplementedError


class ManualClock(Clock):
    """Deterministic clock (integer epoch seconds). REPLAY sets it to each bar's close time."""

    def __init__(self, t=0):
        self.t = int(t)

    def set(self, t):
        self.t = int(t)

    def advance(self, dt):
        self.t += int(dt)

    def now(self):
        return self.t
