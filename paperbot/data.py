"""Market data: seeded synthetic generator and user CSV loader. No network."""
import csv, random
from collections import namedtuple
from decimal import Decimal as D, ROUND_DOWN, ROUND_UP

Bar = namedtuple("Bar", "ts open high low close volume")   # ts = bar open time (epoch s)
CENT = D("0.01")


def _q(x, r=ROUND_DOWN):
    return D(x).quantize(CENT, rounding=r)


def synthetic_bars(seed, n, start_ts=1_700_000_000, interval=60, start_price="60000", vol=0.004,
                   shocks=None, start_index=0):
    """Seeded random walk. shocks = {index: pct} applies an opening gap at that bar index."""
    rng = random.Random(seed)
    shocks = shocks or {}
    start_ts -= start_ts % interval
    prev = D(start_price)
    out = []
    for i in range(start_index, start_index + n):
        o = _q(prev * (1 + D(str(shocks.get(i, 0)))))
        c = _q(o * (1 + D(repr(rng.gauss(0, vol)))))
        h = _q(max(o, c) * (1 + D(repr(abs(rng.gauss(0, vol / 2))))), ROUND_UP)
        lo = _q(min(o, c) * (1 - D(repr(abs(rng.gauss(0, vol / 2))))))
        out.append(Bar(start_ts + i * interval, o, h, lo, c, D(rng.randint(1, 100))))
        prev = c
    return out


def load_csv(path):
    with open(path, newline="") as f:
        return [Bar(int(r["ts"]), D(r["open"]), D(r["high"]), D(r["low"]), D(r["close"]), D(r["volume"]))
                for r in csv.DictReader(f)]


Kline = namedtuple("Kline", "open_time open high low close volume close_time")   # times in epoch ms


class KlineUnitError(ValueError):
    """Unknown, ambiguous or mixed timestamp unit in a kline file. Fail closed: caller must halt."""


_UNIT_DIV = {13: 1, 16: 1000}   # ms = 13 digits, us = 16 digits (Binance Vision spot >= 2025-01-01)


def _unit_of(raw, where):
    t = raw.strip()
    if not t.isdigit():
        raise KlineUnitError("non-integer timestamp %r at %s" % (raw, where))
    n = len(t.lstrip("0") or "0")
    if n not in _UNIT_DIV:
        raise KlineUnitError("timestamp %s has %d digits (only ms=13 / us=16 accepted) at %s" % (t, n, where))
    return n


BINANCE_KLINE_HEADER = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count",
                        "taker_buy_volume", "taker_buy_quote_volume", "ignore"]   # USD-M futures files carry this row


def read_klines(path):
    """Binance Vision kline CSV, headerless (spot) or with exactly one BINANCE_KLINE_HEADER row as the first
    non-empty row (USD-M futures). Any other non-integer row fails closed. Unit detected per file from digit
    count; every open_time and close_time in the file must share it. Returns Klines with times normalised to ms."""
    unit, out, first = None, [], True
    with open(path, newline="") as f:
        for i, r in enumerate(csv.reader(f), 1):
            if not r:
                continue
            if first:
                first = False
                if [c.strip() for c in r] == BINANCE_KLINE_HEADER:
                    continue
            where = "%s line %d" % (path, i)
            for raw in (r[0], r[6]):
                u = _unit_of(raw, where)
                if unit is None:
                    unit = u
                elif u != unit:
                    raise KlineUnitError("mixed timestamp units in one file at %s" % where)
            div = _UNIT_DIV[unit]
            o, c = int(r[0]), int(r[6])
            if o % div or (c + 1) % div:
                raise KlineUnitError("sub-ms precision lost converting at %s" % where)
            if c <= o:
                raise KlineUnitError("close_time %s not after open_time %s at %s" % (c, o, where))
            out.append(Kline(o // div, D(r[1]), D(r[2]), D(r[3]), D(r[4]), D(r[5]), (c + 1) // div - 1))
    return out


def klines_to_bars(klines):
    """ms Klines -> engine Bars (ts = open time, epoch s). Run validate_series on the result."""
    out = []
    for k in klines:
        if k.open_time % 1000:
            raise KlineUnitError("open_time %s not on a whole second" % k.open_time)
        out.append(Bar(k.open_time // 1000, k.open, k.high, k.low, k.close, k.volume))
    return out


def write_csv(path, bars):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(Bar._fields)
        for b in bars:
            w.writerow([str(x) for x in b])
