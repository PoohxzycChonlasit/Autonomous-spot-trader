"""PAPER-002 reliability. Synthetic clocks and one short wall-clock smoke. Not alpha."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from paperbot.clock import Clock
from paperbot.shadow.pace import run_paced
from paperbot.shadow.session import ShadowSession
from research.qr004.synthetic_collector import sha256_file
from tests.test_paper001_shadow import SEAL, SEAL_HASHES, _event
from tests.test_qr005_coverage import book, ms


ROOT = Path(__file__).resolve().parents[1]


class SharedClock:
    def __init__(self, start):
        self.t = float(start)

    def now(self):
        return self.t

    def sleep(self, dt):
        if dt < 0:
            raise AssertionError("sleep went backwards")
        self.t += float(dt)


class IntClock(Clock):
    def __init__(self, shared):
        self.shared = shared

    def now(self):
        return int(self.shared.now())


def _paced_events():
    origin = 1_700_000_000_000
    events = []
    for index, delta in enumerate((0, 1_000, 2_000)):
        stamp = origin + delta
        events.append(_event("pace-%d" % index, book(stamp, index + 1, "1998", "2000")))
    return events


class TestShadowReliability(unittest.TestCase):
    def test_seal_bytes_unchanged(self):
        for name, digest in SEAL_HASHES.items():
            self.assertEqual(sha256_file(SEAL / name), digest)

    def test_gap_reaches_coverage_and_is_not_healthy(self):
        te = ms(8, 15)
        anchor = book(te - 900_000, 1, "1998", "2000")
        fresh = book(te - 30_000, 2, "1998", "2001")
        with tempfile.TemporaryDirectory() as directory:
            session = ShadowSession(directory, IntClock(SharedClock(1_800_000_000)), "offline-fake", SEAL)
            self.assertEqual(session.ingest(_event("anchor", anchor)), "recorded")
            self.assertEqual(session.ingest(_event("fresh", fresh)), "recorded")
            self.assertEqual(session.infrastructure()["gaps"], 1)
            session.feature_seal(te, te)
            report = session.evaluate([te], te, te)
            strategy = report["strategy"]
            self.assertEqual(strategy["diagnoses"][str(te)], "DISCONNECT")
            self.assertGreater(strategy["coverage_unknown"], 0)
            self.assertFalse(strategy["final_study"])
            self.assertEqual(strategy["role"], "SLICE")
            self.assertFalse(strategy["alpha_evidence"])
            self.assertNotEqual(strategy["acceptance_label"], "RESEARCH_PASS")
            session.close()

    def test_timestamp_and_st_failures_are_preserved(self):
        te = ms(9, 0)
        anchor = book(te - 900_000, 1, "1998", "2000")
        fresh = book(te - 30_000, 2, "1998", "2001")
        bad_clock = book(te - 10_000, 3, "1998", "2000")
        mismatched = _event("mismatch", bad_clock)
        mismatched["receipt_ts_ms"] = bad_clock["R"] + 5
        wrong_st = book(te - 20_000, 4, "1998", "2000")
        wrong_st["st"] = 2
        right_st = book(te - 25_000, 5, "1998", "2000")
        right_st["st"] = 1
        with tempfile.TemporaryDirectory() as directory:
            session = ShadowSession(
                directory, IntClock(SharedClock(1_800_000_100)), "offline-fake", SEAL,
                max_source_gap_ms=10**12,
            )
            self.assertEqual(session.ingest(_event("anchor", anchor)), "recorded")
            self.assertEqual(session.ingest(_event("fresh", fresh)), "recorded")
            self.assertEqual(session.ingest(mismatched), "invalid")
            self.assertEqual(session.state["rows_by_id"]["mismatch"]["defect"], "timestamp_mismatch")
            self.assertNotIn("mismatch", session.state["observation_ids"])
            self.assertEqual(session.ingest(_event("st", wrong_st)), "invalid")
            self.assertEqual(session.state["rows_by_id"]["st"]["defect"], "st")
            self.assertEqual(session.ingest({
                "event_id": "bad", "source_ts_ms": te, "receipt_ts_ms": te, "quote": [],
            }), "invalid")
            self.assertIn("bad", session.state["invalid_ids"])
            self.assertEqual(session.ingest(_event("okst", right_st)), "recorded")
            session.feature_seal(te, te)
            report = session.evaluate([te], te, te)
            self.assertEqual(report["strategy"]["diagnoses"][str(te)], "DISCONNECT")
            self.assertFalse(report["strategy"]["final_study"])
            self.assertGreater(report["infrastructure"]["invalid"], 0)
            session.close()

    def test_paced_clock_heartbeats_and_crash_replay(self):
        shared = SharedClock(5_000)
        events = _paced_events()
        with tempfile.TemporaryDirectory() as directory:
            clock = IntClock(shared)
            session = ShadowSession(directory, clock, "offline-fake", SEAL, max_source_gap_ms=10**12)

            def crash_sleep(dt):
                shared.sleep(dt)
                raise RuntimeError("crash")

            with self.assertRaises(RuntimeError):
                run_paced(
                    session, events, heartbeat_s=1, now=shared.now, sleep=crash_sleep,
                    max_runtime_s=2, autostop=False,
                )
            self.assertEqual(session.infrastructure()["observations"], 1)
            self.assertFalse(session.state["stopped"])
            session.close()

            restarted = ShadowSession(directory, IntClock(shared), "offline-fake", SEAL, max_source_gap_ms=10**12)
            health = run_paced(
                restarted, events, heartbeat_s=1, now=shared.now, sleep=shared.sleep,
                max_runtime_s=2,
            )
            self.assertEqual(health["observations"], 3)
            self.assertGreaterEqual(health["duplicates"], 1)
            self.assertGreaterEqual(health["heartbeat_count"], 3)
            self.assertGreaterEqual(health["uptime_s"], 2)
            self.assertFalse(health["running"])
            self.assertEqual(restarted.verify(), "ok")
            restarted.close()

    def test_unsorted_receipts_are_refused(self):
        events = list(reversed(_paced_events()))
        with tempfile.TemporaryDirectory() as directory:
            shared = SharedClock(9_000)
            session = ShadowSession(directory, IntClock(shared), "offline-fake", SEAL)
            with self.assertRaises(ValueError):
                run_paced(session, events, heartbeat_s=1, now=shared.now, sleep=shared.sleep, max_runtime_s=2)
            self.assertEqual(session.infrastructure()["observations"], 0)
            session.close()

    def test_wall_clock_smoke(self):
        with tempfile.TemporaryDirectory() as directory:
            events = os.path.join(directory, "events.jsonl")
            state = os.path.join(directory, "state")
            with open(events, "w", encoding="utf-8") as handle:
                for event in _paced_events():
                    handle.write(json.dumps(event) + "\n")
            started = subprocess.run(
                [sys.executable, "-m", "paperbot.shadow", "pace",
                 "--source", "offline-fake", "--events", events, "--state-dir", state,
                 "--heartbeat-s", "1", "--max-runtime-s", "2"],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(started.returncode, 0, started.stderr)
            payload = json.loads(started.stdout)
            health = payload["infrastructure"]
            print(json.dumps(payload, sort_keys=True))
            self.assertEqual(payload["status"], "STOPPED")
            self.assertEqual(health["observations"], 3)
            self.assertEqual(health["duplicates"], 0)
            self.assertGreaterEqual(health["uptime_s"], 1)
            self.assertLessEqual(health["uptime_s"], 5)
            self.assertGreaterEqual(health["heartbeat_count"], 2)
            self.assertEqual(health["live_ingestion"], "DISABLED")
            self.assertFalse(health["running"])
            status = subprocess.run(
                [sys.executable, "-m", "paperbot.shadow", "status", "--state-dir", state],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(status.returncode, 0, status.stderr)
            monitor = json.loads(status.stdout)
            self.assertEqual(monitor["infrastructure"]["observations"], 3)
            self.assertGreaterEqual(monitor["infrastructure"]["uptime_s"], 1)


if __name__ == "__main__":
    unittest.main()
