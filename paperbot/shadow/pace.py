"""Bounded offline pacing. No market socket. Time is injected by the caller."""

import time

from paperbot.clock import Clock

from .session import ShadowStopped


class WallClock(Clock):
    """Seconds since the Unix epoch. Used only by the offline paced runner."""

    def now(self):
        return int(time.time())


def run_paced(session, events, heartbeat_s, now, sleep, max_runtime_s=3.0, autostop=True):
    """Ingest events in receipt order.

    The receipt gaps are compressed so the run lasts at most max_runtime_s.
    Heartbeats use the injected clock, which is the wall clock in the smoke test.
    A repeated event id is recorded as a duplicate, not as a second observation.
    """
    if session.state["stopped"]:
        raise ShadowStopped("shadow session is stopped")
    if heartbeat_s <= 0:
        raise ValueError("heartbeat interval must be positive")
    if max_runtime_s < 0:
        raise ValueError("max runtime cannot be negative")
    receipts = []
    for event in events:
        receipts.append(int(event["receipt_ts_ms"]))
    if any(receipts[index] > receipts[index + 1] for index in range(len(receipts) - 1)):
        raise ValueError("receipt timestamps are not monotonic")
    span = receipts[-1] - receipts[0] if receipts else 0
    scale = 0.0 if span == 0 else min(float(max_runtime_s) / float(span), 0.001)
    origin = receipts[0] if receipts else 0
    started = float(now())
    next_hb = started

    def beat(current):
        nonlocal next_hb
        while current + 1e-9 >= next_hb:
            session.heartbeat()
            next_hb += float(heartbeat_s)

    try:
        beat(started)
        for event, receipt in zip(events, receipts):
            due = started + (receipt - origin) * scale
            while float(now()) + 1e-9 < due:
                current = float(now())
                beat(current)
                wait = min(due - current, max(0.0, next_hb - current))
                if wait <= 0:
                    break
                sleep(wait)
            beat(float(now()))
            session.ingest(event)
            if event.get("decision_te_ms") is not None and event.get("seal_ts_ms") is not None:
                session.feature_seal(event["decision_te_ms"], event["seal_ts_ms"])
    finally:
        if autostop and not session.state["stopped"]:
            session.stop()
    return session.infrastructure()
