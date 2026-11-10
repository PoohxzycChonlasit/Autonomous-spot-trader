"""Bounded event input. The only transport is an in-memory or local synthetic file."""

import json

from research.qr004.synthetic_collector import FORBIDDEN_PATH_MARKERS, Blocked


class FakeTransport:
    """Yield copies of already-built events. Timestamps are left unchanged."""

    source_id = "offline-fake"

    def __init__(self, events):
        self.events = tuple(events)

    def __iter__(self):
        for event in self.events:
            yield dict(event)


def refuse_archive_path(path):
    text = str(path).replace("\\", "/").lower()
    for marker in FORBIDDEN_PATH_MARKERS:
        if marker in text:
            raise Blocked("event file matches a forbidden archive marker: %s" % marker)


def load_jsonl(path):
    """Read one synthetic JSON object per line. Does not open a market socket."""
    refuse_archive_path(path)
    events = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                events.append(json.loads(line))
    return events
