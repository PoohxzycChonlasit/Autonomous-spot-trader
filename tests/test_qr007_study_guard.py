"""QR-007 study guard. A slice is not a completed research study.

The study start is the sealed capture time. The stop is the earlier of the
90-day boundary and an evidenced 2,000th scored strategy trade. Synthetic
output is not alpha evidence.
"""

import inspect
import os
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from research.qr004.synthetic_collector import (
    BLOCK_LENGTH,
    BOOTSTRAP_REPLICATES,
    N_MAX,
    N_MIN,
    Blocked,
    acceptance_label,
    presentation_label,
    run_study,
    study_calendar,
    study_stop_mark,
    verify_seal,
)
from tests.test_qr005_coverage import SEAL_DIR, grid, run, slot_books

CAPTURE = datetime(2026, 11, 11, 4, 10, 49, tzinfo=timezone.utc)


def stamp(clock):
    return int(clock.timestamp() * 1000)


def independent_study_marks(capture):
    """Day-by-day 01:00–22:45 walk. This does not call the harness."""
    stop = capture + timedelta(days=90)
    slots = []
    day = capture.date()
    last = stop.date()
    while day <= last:
        minute = 60
        while minute <= 22 * 60 + 45:
            hour, mins = divmod(minute, 60)
            clock = datetime(day.year, day.month, day.day, hour, mins, tzinfo=timezone.utc)
            if capture < clock < stop:
                slots.append(stamp(clock))
            minute += 15
        day += timedelta(days=1)
    return slots


class TestStudyBoundary(unittest.TestCase):
    def test_seal_and_thresholds_are_unchanged(self):
        seal = verify_seal(SEAL_DIR)
        self.assertEqual(
            seal["protocol_sha256"],
            "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3",
        )
        self.assertEqual(seal["capture_start_utc"], "2026-11-11T04:10:49Z")
        self.assertEqual(N_MIN, 960)
        self.assertEqual(N_MAX, 2000)
        self.assertEqual(BLOCK_LENGTH, 32)
        self.assertEqual(BOOTSTRAP_REPLICATES, 10000)
        self.assertEqual(
            acceptance_label(N_MIN, Decimal("0.01"), Decimal("0.01"), False, False),
            "RESEARCH_PASS",
        )
        self.assertEqual(presentation_label("SLICE", "RESEARCH_PASS"), "SLICE")
        self.assertEqual(presentation_label("FINAL_STUDY", "RESEARCH_PASS"), "RESEARCH_PASS")

    def test_full_calendar_comes_from_the_seal(self):
        expected = independent_study_marks(CAPTURE)
        derived = study_calendar(stamp(CAPTURE))
        self.assertEqual(derived, expected)
        self.assertGreater(len(derived), N_MAX)
        first = datetime.fromtimestamp(derived[0] / 1000, tz=timezone.utc)
        last = datetime.fromtimestamp(derived[-1] / 1000, tz=timezone.utc)
        stop = CAPTURE + timedelta(days=90)
        self.assertEqual((first.hour, first.minute), (4, 15))
        self.assertEqual((last.hour, last.minute), (4, 0))
        self.assertLess(derived[-1], stamp(stop))
        four_fifteen = datetime(stop.year, stop.month, stop.day, 4, 15, tzinfo=timezone.utc)
        self.assertNotIn(stamp(four_fifteen), derived)

    def test_caller_window_cannot_become_the_study(self):
        calendar = study_calendar(stamp(CAPTURE))
        with self.assertRaises(Blocked) as rejected:
            run_study(
                SEAL_DIR, [], [],
                window_start=calendar[10], window_end=calendar[20],
            )
        self.assertIn("sealed manifest", str(rejected.exception))
        empty = run_study(SEAL_DIR, [], [])
        again = run_study(SEAL_DIR, [], [])
        self.assertEqual(empty.role, "FINAL_STUDY")
        self.assertEqual(empty.stop_reason, "CALENDAR")
        self.assertEqual(empty.stop_time, calendar[-1])
        self.assertEqual(empty.scheduled, calendar)
        self.assertEqual(empty.coverage_considered, len(calendar))
        self.assertEqual(empty.coverage_unknown, len(calendar))
        self.assertEqual(empty.acceptance_label, "DATA_BLOCKED")
        self.assertNotEqual(empty.acceptance_label, "RESEARCH_PASS")
        self.assertFalse(empty.alpha_evidence)
        self.assertEqual(empty.coverage_considered, again.coverage_considered)
        self.assertEqual(empty.stop_time, again.stop_time)
        self.assertEqual(empty.acceptance_label, again.acceptance_label)

    def test_partial_slice_is_not_a_study_pass(self):
        slots = grid(8, 0, 8, 45)
        quotes = []
        for index, te in enumerate(slots):
            quotes.extend(slot_books(te, 1000 + index * 10, "2", "4", exit_bid_qty="10"))
        result = run(quotes, slots, window_start=slots[0], window_end=slots[-1])
        self.assertEqual(result.role, "SLICE")
        self.assertEqual(result.stop_reason, "SLICE")
        self.assertIsNone(result.stop_time)
        self.assertEqual(result.coverage_considered, 4)
        self.assertLess(result.coverage_considered, len(study_calendar(stamp(CAPTURE))))
        self.assertNotEqual(result.acceptance_label, "RESEARCH_PASS")
        self.assertFalse(result.alpha_evidence)
        self.assertNotIn("positive alpha", result.note)

    def test_false_early_stop_is_rejected(self):
        calendar = study_calendar(stamp(CAPTURE))
        with self.assertRaises(Blocked) as counted:
            run_study(SEAL_DIR, [], [calendar[0]], claimed_scored=N_MAX)
        self.assertIn("not evidenced", str(counted.exception))
        with self.assertRaises(Blocked) as timed:
            run_study(SEAL_DIR, [], [calendar[0]], claimed_stop_time=calendar[0])
        self.assertIn("not evidenced", str(timed.exception))
        with self.assertRaises(Blocked):
            run_study(SEAL_DIR, [], [calendar[0], calendar[0]])
        with self.assertRaises(Blocked):
            run_study(SEAL_DIR, [], [calendar[1], calendar[0]])

    def test_omitted_first_middle_and_final_marks_stay_scheduled(self):
        calendar = study_calendar(stamp(CAPTURE))
        omitted = [calendar[0], calendar[len(calendar) // 2], calendar[-1]]
        records = [te for te in calendar if te not in omitted]
        result = run_study(SEAL_DIR, [], records)
        self.assertEqual(result.role, "FINAL_STUDY")
        self.assertEqual(result.coverage_considered, len(calendar))
        self.assertNotEqual(result.coverage_considered, len(records))
        self.assertEqual(result.omitted, omitted)
        for te in omitted:
            self.assertEqual(result.diagnoses[te], "MISSING_DECISION")
            self.assertNotIn(te, result.ofi)
        self.assertGreater(Decimal(result.coverage_unknown) / Decimal(result.coverage_considered), Decimal("0.05"))
        self.assertEqual(result.acceptance_label, "DATA_BLOCKED")
        self.assertFalse(result.alpha_evidence)

    def test_slice_coverage_boundary_is_unchanged(self):
        slots = grid(1, 0, 5, 45)
        self.assertEqual(len(slots), 20)
        one_quotes = []
        two_quotes = []
        for index, te in enumerate(slots):
            books = slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2")
            if index >= 1:
                one_quotes.extend(books)
            if index >= 2:
                two_quotes.extend(books)
        one = run(one_quotes, slots[1:], window_start=slots[0], window_end=slots[-1])
        two = run(two_quotes, slots[2:], window_start=slots[0], window_end=slots[-1])
        self.assertEqual(one.role, "SLICE")
        self.assertEqual(one.coverage_unknown, 1)
        self.assertEqual(one.coverage_considered, 20)
        self.assertEqual(Decimal(1) / Decimal(20), Decimal("0.05"))
        self.assertEqual(one.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertEqual(two.coverage_unknown, 2)
        self.assertEqual(two.acceptance_label, "DATA_BLOCKED")
        self.assertNotEqual(one.acceptance_label, "RESEARCH_PASS")
        self.assertNotEqual(two.acceptance_label, "RESEARCH_PASS")
        self.assertFalse(one.alpha_evidence)
        self.assertFalse(two.alpha_evidence)

    def test_stop_cut_uses_the_third_score_and_the_sealed_limit(self):
        calendar = [1_000, 2_000, 3_000, 4_000, 5_000]
        scored = [1_000, 3_000, 4_000, 5_000]
        self.assertEqual(study_stop_mark(scored, calendar, 3), 4_000)
        self.assertEqual(study_stop_mark([1_000], calendar, 3), 5_000)
        with self.assertRaises(Blocked):
            study_stop_mark([3_000, 1_000], calendar, 3)
        full = study_calendar(stamp(CAPTURE))
        self.assertEqual(study_stop_mark(full[:N_MAX], full, N_MAX), full[N_MAX - 1])
        self.assertEqual(study_stop_mark([], full, N_MAX), full[-1])
        self.assertEqual(N_MAX, 2000)
        source = inspect.getsource(run_study)
        self.assertIn("study_stop_mark(", source)
        self.assertIn("calendar, N_MAX", source)

    @unittest.skipUnless(
        os.environ.get("QR_SLOW") == "1",
        "set QR_SLOW=1 to run the 2000-trade integration",
    )
    def test_evidenced_two_thousandth_trade_stops_before_day_90(self):
        calendar = study_calendar(stamp(CAPTURE))
        scored_marks = calendar[:N_MAX]
        quotes = []
        for index, te in enumerate(scored_marks):
            quotes.extend(slot_books(te, 1000 + index * 10, "2", "4", exit_bid_qty="10"))
        result = run_study(
            SEAL_DIR, quotes, scored_marks,
            claimed_scored=N_MAX, claimed_stop_time=scored_marks[-1],
        )
        self.assertEqual(result.role, "FINAL_STUDY")
        self.assertEqual(result.stop_reason, "SCORED_2000")
        self.assertEqual(result.stop_time, scored_marks[-1])
        self.assertEqual(len(result.scored_strategy), N_MAX)
        self.assertEqual(result.scheduled, scored_marks)
        self.assertNotIn(calendar[N_MAX], result.scheduled)
        self.assertLess(len(result.scheduled), len(calendar))
        self.assertEqual(result.coverage_unknown, 0)
        self.assertEqual(result.coverage_considered, N_MAX)
        self.assertLessEqual(result.max_open["strategy"], 1)
        self.assertLessEqual(result.max_open["random"], 1)
        self.assertNotEqual(result.acceptance_label, "RESEARCH_PASS")
        self.assertFalse(result.alpha_evidence)
        self.assertNotIn("positive alpha", result.note)


if __name__ == "__main__":
    unittest.main()
