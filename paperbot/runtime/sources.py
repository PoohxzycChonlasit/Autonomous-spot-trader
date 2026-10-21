"""Pluggable data sources. Replay/synthetic only; LiveSource is a refused slot (owner approval required)."""
from paperbot.config import ModeRefused


class LiveSource:
    kind = "live"

    def __init__(self, *a, **k):
        raise ModeRefused("live data source refused: DATA BLOCKED (HTTP 451); separate owner approval required")


class ReplaySource:
    """Already-loaded bars grouped by UTC day: {day: [bar, ...]}. The runtime validates each day on load.
    drop: set of open_times withheld from next() and only delivered by resync() (fault injection)."""
    kind = "replay"

    def __init__(self, days, drop=()):
        self.days = days; self.drop = set(drop); self.loaded_days = []

    def day_iter(self):
        for d in sorted(self.days):
            self.loaded_days.append(d)
            yield d, self.days[d]

    def resync(self, from_open_time, to_open_time, validated):
        return [b for b in validated if from_open_time < b["open_time"] < to_open_time]


SyntheticSource = ReplaySource
