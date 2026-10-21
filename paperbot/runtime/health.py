"""Stream health (OK -> STALE -> DOWN -> RESYNCING -> OK), bounded-jitter reconnect backoff, gap detection.
Backoff applies to data-source reconnects only; never to orders. HTTP 451 is terminal (not backoff-able)."""
import random

OK, STALE, DOWN, RESYNCING = "OK", "STALE", "DOWN", "RESYNCING"


def backoff_delay(n, base, cap, jitter_frac, rng):
    """delay = min(cap, base*2^n) * (1 +/- U(0, jitter_frac)), clamped to [0, cap]."""
    d = min(cap, base * (2 ** n))
    d *= 1 + rng.uniform(-jitter_frac, jitter_frac)
    return max(0.0, min(cap, d))


class StreamHealth:
    def __init__(self, interval, cfg, seed=0):
        self.interval = interval
        self.stale_s = cfg["stale_after_intervals"] * interval
        self.dead_s = cfg["dead_after_intervals"] * interval
        self.cfg = cfg
        self.state = OK
        self.last_event_t = None          # clock time of the last good event
        self.attempts = []                # reconnect attempt times (for per-hour cap)
        self.delays = []
        self.next_reconnect_at = None
        self.degraded = False
        self.rng = random.Random(seed)
        self.confirm = 0

    def observe_event(self, now):
        self.last_event_t = now

    def on_silence(self, now):
        """Returns list of transitions/actions taken."""
        out = []
        if self.last_event_t is None:
            return out
        quiet = now - self.last_event_t
        if quiet > self.dead_s and self.state in (OK, STALE):
            self.state = DOWN; out.append(DOWN)
        elif quiet > self.stale_s and self.state == OK:
            self.state = STALE; out.append(STALE)
        if self.state == DOWN and (self.next_reconnect_at is None or now >= self.next_reconnect_at):
            hour = [t for t in self.attempts if now - t < 3600]
            if len(hour) >= self.cfg["max_reconnect_attempts_per_hour"]:
                self.degraded = True; out.append("DEGRADED")
            else:
                d = backoff_delay(len(self.delays), self.cfg["backoff_base_s"], self.cfg["backoff_cap_s"],
                                  self.cfg["backoff_jitter_frac"], self.rng)
                self.attempts.append(now); self.delays.append(d)
                self.next_reconnect_at = now + d; out.append("RECONNECT")
        return out

    def begin_resync(self):
        self.state = RESYNCING; self.confirm = 0

    def good_bar(self):
        """A fresh, continuous bar while RESYNCING/STALE counts toward recover_confirm_bars."""
        if self.state == OK:
            return True
        self.confirm += 1
        if self.confirm >= self.cfg["recover_confirm_bars"]:
            self.state = OK; self.confirm = 0; self.delays = []; self.next_reconnect_at = None
            self.degraded = False
            return True
        return False


def bar_gap(prev, bar, interval):
    """Kline continuity (open_time strictly prev+interval) and aggregate-trade id continuity when present."""
    if prev is None:
        return None
    if bar["open_time"] != prev["open_time"] + interval:
        return {"kind": "open_time", "from": prev["open_time"], "to": bar["open_time"]}
    if bar.get("first_agg") is not None and prev.get("last_agg") is not None and bar["first_agg"] != prev["last_agg"] + 1:
        return {"kind": "agg_id", "from": prev["last_agg"], "to": bar["first_agg"]}
    return None


def trade_gap(prev_id, tid):
    """Trades: id must be prev+1. Returns ('dup'|'gap'|None, detail)."""
    if prev_id is None or tid == prev_id + 1:
        return None
    if tid <= prev_id:
        return "dup"
    return "gap"
