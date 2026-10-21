"""Deterministic non-soak REPLAY scenario with the SHIPPED runtime config (unknown_order_terminal false/absent).
Prints the journal chain rows as JSON lines. Run against any checkout: PYTHONPATH=<checkout> python3 make_golden.py"""
import calendar, json, os, sys, tempfile
from paperbot.clock import ManualClock
from paperbot.runtime.runtime import Runtime

T0 = calendar.timegm((2026, 9, 21, 0, 0, 0)); M = 900


def scenario(state_dir):
    clock = ManualClock(T0)
    rt = Runtime(state_dir, clock, mode="REPLAY", interval=M, engineering_edge_factor=1.0)
    px = [2000.0] * 8 + [2000.0, 2015.0, 2030.0] + [2000.0] * 4 + [2000.0, 1985.0, 1970.0] + [2000.0] * 4
    ent = {T0 + 4 * 3600 + 8 * M: "LONG", T0 + 4 * 3600 + 15 * M: "LONG"}
    rt.signal = lambda bar, r: ent.get(bar["open_time"])
    t = T0 + 4 * 3600
    for i, p in enumerate(px):
        o = t + i * M
        clock.set(o + M); rt.on_bar({"open_time": o, "open": p, "high": p, "low": p, "close": p})
        clock.set(o + M + 300); rt.on_silence()
    return rt


def dump(rt):
    return [json.dumps(list(r), separators=(",", ":")) for r in rt.j.rows()]


if __name__ == "__main__":
    d = tempfile.mkdtemp(); sys.stdout.write("\n".join(dump(scenario(os.path.join(d, "s")))) + "\n")
