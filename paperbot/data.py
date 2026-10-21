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


def write_csv(path, bars):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(Bar._fields)
        for b in bars:
            w.writerow([str(x) for x in b])
