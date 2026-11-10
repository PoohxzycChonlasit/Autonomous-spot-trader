"""QR-006 denominator integrity on the sealed UTC session grid.

The coverage denominator is derived from the declared window. Dropping a
scheduled slot does not remove it. Synthetic output is not alpha evidence.
"""

import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from research.qr004.synthetic_collector import Blocked, scheduled_grid, verify_seal
from tests.test_qr005_coverage import (
    DAY,
    SEAL_DIR,
    book,
    full_session_grid,
    grid,
    run,
    slot_books,
)

CAPTURE = datetime(2026, 11, 11, 4, 10, 49, tzinfo=timezone.utc)


def stamp(clock):
    return int(clock.timestamp() * 1000)


def capture_ms():
    return stamp(CAPTURE)


def calendar_marks(start, end, capture):
    """Independent clock walk. This does not call the harness grid."""
    slots = []
    clock = start
    stop = capture + timedelta(days=90)
    while clock <= end:
        te = stamp(clock)
        minutes = clock.hour * 60 + clock.minute
        if capture < clock < stop and 60 <= minutes <= 22 * 60 + 45:
            slots.append(te)
        clock += timedelta(minutes=15)
    return slots


def flat_books(slots):
    quotes = []
    for index, te in enumerate(slots):
        quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
    return quotes


class TestScheduledGrid(unittest.TestCase):
    def test_seal_unchanged(self):
        seal = verify_seal(SEAL_DIR)
        self.assertEqual(
            seal["protocol_sha256"],
            "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3",
        )
        self.assertEqual(seal["capture_start_utc"], "2026-11-11T04:10:49Z")

    def test_full_session_matches_an_independent_clock(self):
        start = DAY.replace(hour=1, minute=0)
        end = DAY.replace(hour=22, minute=45)
        expected = calendar_marks(start, end, CAPTURE)
        derived = scheduled_grid(capture_ms(), stamp(start), stamp(end))
        self.assertEqual(len(expected), 88)
        self.assertEqual(derived, expected)
        self.assertEqual(derived, full_session_grid())
        self.assertEqual(derived[0] % 900_000, 0)
        self.assertEqual(derived[-1] % 900_000, 0)

    def test_capture_morning_starts_at_the_first_mark_after_the_seal(self):
        day = CAPTURE.date()
        start = datetime(day.year, day.month, day.day, 1, 0, tzinfo=timezone.utc)
        end = datetime(day.year, day.month, day.day, 6, 0, tzinfo=timezone.utc)
        expected = calendar_marks(start, end, CAPTURE)
        derived = scheduled_grid(capture_ms(), stamp(start), stamp(end))
        self.assertEqual(derived, expected)
        self.assertEqual(datetime.fromtimestamp(derived[0] / 1000, tz=timezone.utc).hour, 4)
        self.assertEqual(datetime.fromtimestamp(derived[0] / 1000, tz=timezone.utc).minute, 15)
        self.assertNotIn(stamp(start), derived)

    def test_collection_stops_before_ninety_utc_days(self):
        stop = CAPTURE + timedelta(days=90)
        start = datetime(stop.year, stop.month, stop.day, 1, 0, tzinfo=timezone.utc)
        end = datetime(stop.year, stop.month, stop.day, 6, 0, tzinfo=timezone.utc)
        derived = scheduled_grid(capture_ms(), stamp(start), stamp(end))
        four = datetime(stop.year, stop.month, stop.day, 4, 0, tzinfo=timezone.utc)
        four_fifteen = datetime(stop.year, stop.month, stop.day, 4, 15, tzinfo=timezone.utc)
        self.assertIn(stamp(four), derived)
        self.assertNotIn(stamp(four_fifteen), derived)
        self.assertTrue(all(capture_ms() < te < stamp(stop) for te in derived))


class TestOmissionCannotShrinkCoverage(unittest.TestCase):
    def test_omitted_bad_slots_stay_in_the_denominator(self):
        slots = full_session_grid()
        bad = slots[:5]
        quotes = []
        for index, te in enumerate(slots):
            if te in bad:
                quotes.append(book(te - 900_000, index + 1, "1998", "2000"))
            else:
                quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
        honest = run(quotes, slots, window_start=slots[0], window_end=slots[-1])
        kept = slots[5:]
        hidden = run(quotes, kept, window_start=slots[0], window_end=slots[-1])
        again = run(quotes, kept, window_start=slots[0], window_end=slots[-1])
        self.assertEqual(honest.coverage_unknown, 5)
        self.assertEqual(honest.coverage_considered, 88)
        self.assertEqual(hidden.coverage_considered, 88)
        self.assertEqual(hidden.coverage_unknown, 5)
        self.assertEqual(hidden.omitted, bad)
        self.assertEqual(hidden.scheduled, slots)
        for te in bad:
            self.assertEqual(hidden.diagnoses[te], "MISSING_DECISION")
            self.assertNotIn(te, hidden.ofi)
        fake_considered = len(kept)
        fake_unknown = sum(1 for te in kept if hidden.diagnoses[te] != "OK")
        self.assertEqual(fake_unknown, 0)
        self.assertEqual(fake_considered, 83)
        hidden_rate = Decimal(hidden.coverage_unknown) / Decimal(hidden.coverage_considered)
        fake_rate = Decimal(fake_unknown) / Decimal(fake_considered)
        self.assertGreater(hidden_rate, fake_rate)
        self.assertEqual(hidden_rate, Decimal(5) / Decimal(88))
        self.assertEqual(hidden.acceptance_label, "DATA_BLOCKED")
        self.assertFalse(hidden.alpha_evidence)
        self.assertNotIn("positive alpha", hidden.note)
        self.assertEqual(hidden.coverage_unknown, again.coverage_unknown)
        self.assertEqual(hidden.omitted, again.omitted)
        self.assertEqual(hidden.ofi, again.ofi)

    def test_missing_first_and_final_slots_remain_scheduled(self):
        slots = full_session_grid()
        middle = slots[1:-1]
        result = run(
            flat_books(middle), middle,
            window_start=slots[0], window_end=slots[-1],
        )
        self.assertEqual(result.coverage_considered, 88)
        self.assertNotEqual(result.coverage_considered, len(middle))
        self.assertEqual(result.omitted, [slots[0], slots[-1]])
        self.assertEqual(result.diagnoses[slots[0]], "MISSING_DECISION")
        self.assertEqual(result.diagnoses[slots[-1]], "MISSING_DECISION")
        self.assertNotIn(slots[0], result.ofi)
        self.assertNotIn(slots[-1], result.ofi)
        self.assertEqual(result.coverage_unknown, 2)
        self.assertEqual(result.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(result.alpha_evidence)

    def test_duplicate_and_unordered_records_are_rejected(self):
        slots = grid(1, 0, 1, 15)
        with self.assertRaises(Blocked) as duplicate:
            run([], [slots[0], slots[0]], window_start=slots[0], window_end=slots[1])
        self.assertIn("duplicate", str(duplicate.exception))
        with self.assertRaises(Blocked) as unordered:
            run([], [slots[1], slots[0]], window_start=slots[0], window_end=slots[1])
        self.assertIn("time order", str(unordered.exception))

    def test_off_grid_and_out_of_window_do_not_enter_the_denominator(self):
        slots = grid(8, 0, 8, 45)
        off = slots[0] + 60_000
        off_result = run([], [off], window_start=slots[0], window_end=slots[0])
        self.assertEqual(off_result.diagnoses[off], "OFF_GRID")
        self.assertEqual(off_result.diagnoses[slots[0]], "MISSING_DECISION")
        self.assertEqual(off_result.coverage_considered, 1)
        self.assertNotIn(off, off_result.scheduled)
        outside = run([], [slots[3]], window_start=slots[0], window_end=slots[0])
        self.assertEqual(outside.diagnoses[slots[3]], "OUT_OF_WINDOW")
        self.assertEqual(outside.coverage_considered, 1)
        self.assertEqual(outside.scheduled, [slots[0]])
        self.assertNotIn(slots[3], outside.ofi)

    def test_partial_window_counts_every_mark_inside_it(self):
        slots = grid(1, 0, 2, 0)
        self.assertEqual(len(slots), 5)
        supplied = [slots[0], slots[2], slots[4]]
        result = run(
            flat_books(supplied), supplied,
            window_start=slots[0], window_end=slots[-1],
        )
        self.assertEqual(result.scheduled, slots)
        self.assertEqual(result.coverage_considered, 5)
        self.assertEqual(result.omitted, [slots[1], slots[3]])
        self.assertEqual(result.coverage_unknown, 2)

    def test_exact_five_percent_and_the_step_above_it(self):
        slots = grid(1, 0, 5, 45)
        self.assertEqual(len(slots), 20)
        one = run(
            flat_books(slots[1:]), slots[1:],
            window_start=slots[0], window_end=slots[-1],
        )
        two = run(
            flat_books(slots[2:]), slots[2:],
            window_start=slots[0], window_end=slots[-1],
        )
        self.assertEqual(one.coverage_unknown, 1)
        self.assertEqual(one.coverage_considered, 20)
        self.assertEqual(Decimal(1) / Decimal(20), Decimal("0.05"))
        self.assertFalse(one.failure_blocked)
        self.assertEqual(one.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertEqual(two.coverage_unknown, 2)
        self.assertEqual(Decimal(two.coverage_unknown) / Decimal(20), Decimal("0.10"))
        self.assertEqual(two.acceptance_label, "DATA_BLOCKED")
        self.assertFalse(one.alpha_evidence)
        self.assertFalse(two.alpha_evidence)

    def test_empty_and_invalid_windows(self):
        empty_start = DAY.replace(hour=1, minute=1)
        empty_end = DAY.replace(hour=1, minute=14)
        empty = run([], [], window_start=stamp(empty_start), window_end=stamp(empty_end))
        self.assertEqual(empty.scheduled, [])
        self.assertEqual(empty.coverage_considered, 0)
        self.assertEqual(empty.coverage_unknown, 0)
        self.assertEqual(empty.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(empty.alpha_evidence)
        with self.assertRaises(Blocked) as invalid:
            run([], [], window_start=stamp(empty_end), window_end=stamp(empty_start))
        self.assertIn("before start", str(invalid.exception))
        with self.assertRaises(Blocked):
            run([], [], window_start=None, window_end=None)

    def test_failure_gate_still_blocks_a_missing_entry(self):
        slots = grid(6, 0, 6, 0)
        quotes = slot_books(slots[0], 50, "2", "6", entry=False, exit_book=False)
        result = run(quotes, slots, window_start=slots[0], window_end=slots[0])
        self.assertEqual(result.coverage_considered, 1)
        self.assertEqual(result.coverage_unknown, 0)
        self.assertEqual(result.attempt_failures, 1)
        self.assertEqual(result.attempt_total, 1)
        self.assertTrue(result.failure_blocked)
        self.assertEqual(result.acceptance_label, "DATA_BLOCKED")
        self.assertFalse(result.alpha_evidence)


if __name__ == "__main__":
    unittest.main()
