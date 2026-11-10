"""PAPER-001 shadow acceptance. Synthetic events only. Not alpha evidence."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from paperbot.clock import ManualClock
from paperbot.shadow.permits import BLOCKER, LiveIngestionDisabled, resolve_permit
from paperbot.shadow.session import ShadowSession, ShadowStopped
from paperbot.shadow.transport import FakeTransport
from research.qr004.synthetic_collector import sha256_file
from tests.test_qr005_coverage import book, ms, slot_books

ROOT = Path(__file__).resolve().parents[1]
SEAL = ROOT / "research" / "artifacts" / "QR-003"
SEAL_HASHES = {
    "protocol_QR-003S_v1.md": "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3",
    "seal.json": "f42d62b440a3a56f2191650b41136c93c06abb424f9dc151707b9ccbac51733d",
    "SHA256SUMS": "adb322a8640152e05c9d5eefaae8ff55214b7fbdbbbdcecb1a32fff32bec801a",
    "SHA256SUMS.sha256": "a181724ec46e750e27fcec072011a977d9bf61f260917da26e64eb9dd42221cd",
}


def _event(event_id, quote, seal_ts=None):
    return {
        "event_id": event_id,
        "source_ts_ms": quote["T"],
        "receipt_ts_ms": quote["R"],
        "seal_ts_ms": seal_ts,
        "quote": quote,
    }


class TestShadowPaper(unittest.TestCase):
    def test_seal_bytes_unchanged(self):
        for name, digest in SEAL_HASHES.items():
            self.assertEqual(sha256_file(SEAL / name), digest)

    def test_live_source_is_disabled(self):
        with self.assertRaises(LiveIngestionDisabled):
            resolve_permit("binance-fstream-bookticker")
        self.assertIn("disabled", BLOCKER.lower())
        permit = resolve_permit("offline-fake")
        self.assertFalse(permit["live_socket"])
        self.assertEqual(permit["kind"], "synthetic")

    def test_fake_transport_keeps_timestamps_and_journal_survives_restart(self):
        te = ms(8, 0)
        first = book(te, 1, "1998", "2000")
        second = book(te + 1_000, 2, "1998", "2000")
        events = list(FakeTransport([
            _event("e1", first, seal_ts=te),
            _event("e2", second, seal_ts=te + 1_000),
        ]))
        self.assertEqual(events[0]["source_ts_ms"], te)
        self.assertEqual(events[0]["receipt_ts_ms"], te)
        with tempfile.TemporaryDirectory() as directory:
            clock = ManualClock(1_700_000_000)
            session = ShadowSession(directory, clock, "offline-fake", SEAL, max_source_gap_ms=5_000)
            self.assertEqual(session.ingest(events[0]), "recorded")
            session.feature_seal(te, te)
            self.assertEqual(session.ingest(events[0]), "duplicate")
            clock.advance(30)
            health = session.heartbeat()
            self.assertEqual(health["duplicates"], 1)
            self.assertEqual(health["uptime_s"], 30)
            self.assertEqual(health["live_ingestion"], "DISABLED")
            session.close()
            # Crash: no stop. A new process opens the same journal.
            restarted = ShadowSession(directory, clock, "offline-fake", SEAL, max_source_gap_ms=5_000)
            self.assertEqual(restarted.verify(), "ok")
            self.assertEqual(restarted.ingest(events[0]), "duplicate")
            self.assertEqual(restarted.ingest(events[1]), "recorded")
            row = restarted.state["rows_by_id"]["e1"]
            self.assertEqual(row["source_ts_ms"], te)
            self.assertEqual(row["receipt_ts_ms"], te)
            self.assertEqual(row["seal_ts_ms"], te)
            self.assertEqual(restarted.state["seals"][te], te)
            self.assertEqual(restarted.infrastructure()["duplicates"], 2)
            restarted.stop()
            with self.assertRaises(ShadowStopped):
                restarted.ingest(events[1])
            self.assertEqual(restarted.verify(), "ok")
            restarted.close()

    def test_invalid_gap_and_strategy_are_separate(self):
        te = ms(8, 15)
        good = book(te - 30_000, 1, "1998", "2000")
        later = book(te, 2, "1999", "2001")
        bad = {"T": te + 1_000, "E": te + 1_000, "R": te + 1_000, "u": 3, "b": "10", "a": "9", "B": "1", "A": "1", "s": "ETHUSDT"}
        with tempfile.TemporaryDirectory() as directory:
            clock = ManualClock(1_700_000_100)
            session = ShadowSession(directory, clock, "offline-fake", SEAL, max_source_gap_ms=1_000)
            self.assertEqual(session.ingest(_event("g", good)), "recorded")
            self.assertEqual(session.ingest(_event("gap", later)), "recorded")
            self.assertEqual(session.infrastructure()["gaps"], 1)
            self.assertEqual(session.ingest(_event("bad", bad)), "invalid")
            self.assertEqual(session.infrastructure()["invalid"], 1)
            self.assertEqual(len(session.state["quotes"]), 2)
            session.close()
        with tempfile.TemporaryDirectory() as directory:
            clock = ManualClock(1_700_000_100)
            session = ShadowSession(directory, clock, "offline-fake", SEAL, max_source_gap_ms=10**12)
            fixture = slot_books(te, 10, "2", "4", exit_bid_qty="10")
            for index, quote in enumerate(fixture):
                self.assertEqual(session.ingest(_event("slot-%d" % index, quote)), "recorded")
            session.feature_seal(te, te)
            report = session.evaluate([te], te, te)
            strategy = report["strategy"]
            health = report["infrastructure"]
            self.assertFalse(strategy["alpha_evidence"])
            self.assertEqual(strategy["role"], "SLICE")
            self.assertNotIn("heartbeat_count", strategy)
            self.assertIn("gaps", health)
            self.assertNotIn("net_pnl", health)
            self.assertNotEqual(strategy["fees"], "UNKNOWN")
            self.assertNotEqual(strategy["net_pnl"], "UNKNOWN")
            self.assertTrue(strategy["report_sha256"])
            self.assertGreaterEqual(strategy["hypothetical_fills"], 1)
            session.stop()
            self.assertFalse(session.infrastructure()["running"])
            session.close()

    def test_cli_refuses_live_source_and_runs_fake_file(self):
        with tempfile.TemporaryDirectory() as directory:
            events = os.path.join(directory, "events.jsonl")
            state = os.path.join(directory, "state")
            quote = book(ms(9, 0), 1, "1998", "2000")
            with open(events, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(_event("cli-1", quote)) + "\n")
            refused = subprocess.run(
                [sys.executable, "-m", "paperbot.shadow", "run",
                 "--source", "binance-fstream-bookticker",
                 "--events", events, "--state-dir", state],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("LIVE_INGESTION_DISABLED", refused.stdout)
            self.assertFalse(os.path.exists(state))
            accepted = subprocess.run(
                [sys.executable, "-m", "paperbot.shadow", "run",
                 "--source", "offline-fake",
                 "--events", events, "--state-dir", state],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            self.assertIn("STOPPED", accepted.stdout)
            status = subprocess.run(
                [sys.executable, "-m", "paperbot.shadow", "status", "--state-dir", state],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(status.returncode, 0, status.stderr)
            payload = json.loads(status.stdout)
            self.assertEqual(payload["infrastructure"]["observations"], 1)
            self.assertEqual(payload["infrastructure"]["live_ingestion"], "DISABLED")


if __name__ == "__main__":
    unittest.main()
