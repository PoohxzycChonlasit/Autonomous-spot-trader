"""Bar validation. Any failure raises DataError; the engine fails closed (halts)."""
from decimal import Decimal as D

STALE_MULT = 2   # stale if (now - bar close) > 2 x interval


class DataError(Exception):
    def __init__(self, kind, msg):
        super().__init__("%s: %s" % (kind, msg))
        self.kind = kind


def check_bar(b):
    if min(b.open, b.high, b.low, b.close) <= 0 or b.volume < 0:
        raise DataError("BAD_OHLC", "non-positive price or negative volume at %s" % b.ts)
    if not (b.low <= min(b.open, b.close) and max(b.open, b.close) <= b.high):
        raise DataError("BAD_OHLC", "OHLC inconsistent at %s" % b.ts)


def check_sequence(prev, b, interval):
    if b.ts == prev.ts:
        raise DataError("DUPLICATE_TS", "duplicate timestamp %s" % b.ts)
    if b.ts < prev.ts:
        raise DataError("OUT_OF_ORDER", "%s after %s" % (b.ts, prev.ts))
    if b.ts != prev.ts + interval:
        raise DataError("MISSING_BAR", "gap %s -> %s" % (prev.ts, b.ts))


def check_fresh(b, now, interval):
    close = b.ts + interval
    if close > now:
        raise DataError("FUTURE_BAR", "bar closes at %s > now %s (incomplete bar)" % (close, now))
    if now - close > STALE_MULT * interval:
        raise DataError("STALE", "bar close %s is %ss old" % (close, now - close))


def validate_series(bars, interval, now=None):
    prev = None
    for b in bars:
        check_bar(b)
        if b.ts % interval:
            raise DataError("MISALIGNED", "ts %s" % b.ts)
        if prev is not None:
            check_sequence(prev, b, interval)
        prev = b
    if now is not None and prev is not None:
        check_fresh(prev, now, interval)
    return True
