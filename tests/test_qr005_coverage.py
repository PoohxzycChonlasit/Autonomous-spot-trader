"""QR-005 coverage and random-baseline checks on hand-built UTC grids.

Synthetic ledgers are fixture arithmetic. They are not evidence of alpha.
"""

import hashlib
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from research.qr004.synthetic_collector import (
    RANDOM_SIGN_SEED,
    Disconnect,
    LCG,
    run_slice,
    verify_seal,
)

ROOT = Path(__file__).resolve().parents[1]
SEAL_DIR = ROOT / "research" / "artifacts" / "QR-003"
DAY = datetime(2026, 11, 12, tzinfo=timezone.utc)


def ms(hour, minute, second=0, day=DAY):
    clock = day.replace(hour=hour, minute=minute, second=second)
    return int(clock.timestamp() * 1000)


def grid(start_hour, start_minute, end_hour, end_minute):
    slots = []
    clock = DAY.replace(hour=start_hour, minute=start_minute)
    end = DAY.replace(hour=end_hour, minute=end_minute)
    while clock <= end:
        slots.append(int(clock.timestamp() * 1000))
        clock += timedelta(minutes=15)
    return slots


def full_session_grid():
    slots = grid(1, 0, 22, 45)
    if len(slots) != 88:
        raise AssertionError("session grid is %s, not 88" % len(slots))
    return slots


def book(t_ms, u, bid, ask, bid_qty="10", ask_qty="10", connection=0):
    return {
        "T": t_ms, "E": t_ms, "R": t_ms, "u": u, "connection": connection,
        "b": str(bid), "B": str(bid_qty), "a": str(ask), "A": str(ask_qty),
        "s": "ETHUSDT",
    }


def slot_books(te, u0, anchor_qty, event_qty, entry=True, exit_book=True,
               entry_ask_qty="10", exit_bid_qty="10", exit_ask_qty="10",
               entry_prices=("1998", "2000"), exit_prices=("1998", "2000"),
               entry_bid_qty=None):
    """Feature quotes stay on connection 0. Fills use connection 1.

    An entry one second after te falls inside the next 15-minute feature
    window. Keeping that quote on the feature connection decreases u and
    makes the next bucket a reversal. The fill connection is separate.
    """
    quotes = [
        book(te - 900_000, u0, "1998", "2000", anchor_qty, connection=0),
        book(te - 30_000, u0 + 1, "1998", "2000", event_qty, connection=0),
    ]
    if entry:
        quotes.append(book(
            te + 1_000, u0 + 2, entry_prices[0], entry_prices[1],
            anchor_qty if entry_bid_qty is None else entry_bid_qty, entry_ask_qty,
            connection=1,
        ))
    if exit_book:
        quotes.append(book(
            te + 900_000 + 1_000, u0 + 3, exit_prices[0], exit_prices[1],
            exit_bid_qty, exit_ask_qty,
            connection=1,
        ))
    return quotes


def run(quotes, slots, **kwargs):
    capture = int(datetime(2026, 11, 11, 4, 10, 49, tzinfo=timezone.utc).timestamp() * 1000)
    if slots:
        default_start = min(slots)
        default_end = max(slots)
    else:
        default_start = 0
        default_end = 0
    return run_slice(
        SEAL_DIR, quotes, slots,
        query_start=kwargs.pop("query_start", capture),
        fetch_time=kwargs.pop("fetch_time", slots[-1] + 20 * 60 * 1000 if slots else capture),
        window_start=kwargs.pop("window_start", default_start),
        window_end=kwargs.pop("window_end", default_end),
        **kwargs,
    )


def feature_digest(result):
    lines = [
        "%s|%s|%s" % (te, result.diagnoses[te], result.ofi.get(te, ""))
        for te in sorted(result.diagnoses)
    ]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def fill_digest(result):
    lines = []
    for item in result.attempts:
        lines.append("|".join(str(part) for part in (
            item.te, item.path, item.status, item.side, item.q,
            item.entry_touch, item.exit_touch, item.P, item.S,
        )))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


class TestCoverageGrid(unittest.TestCase):
    def test_seal_still_matches(self):
        seal = verify_seal(SEAL_DIR)
        self.assertEqual(seal["protocol_sha256"],
                         "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3")

    def test_full_session_counts_every_slot_including_zero_ofi(self):
        slots = full_session_grid()
        quotes = []
        for index, te in enumerate(slots):
            quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
        result = run(quotes, slots)
        hand_unknown = sum(1 for te in slots if result.diagnoses[te] != "OK")
        self.assertEqual(hand_unknown, 0)
        self.assertEqual(result.coverage_unknown, 0)
        self.assertEqual(result.coverage_considered, 88)
        self.assertEqual(len(result.eligible), 88)
        self.assertEqual(len(result.scored_strategy), 0)
        self.assertEqual(result.attempt_total, 0)
        self.assertFalse(result.failure_blocked)
        self.assertEqual(result.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(result.alpha_evidence)
        self.assertEqual(result.baseline_counts["paired"], 88)
        self.assertGreater(result.baseline_counts["zeros"], 0)

    def test_full_grid_four_unknown_is_inside_five_percent(self):
        slots = full_session_grid()
        stale = set(slots[:4])
        quotes = []
        for index, te in enumerate(slots):
            if te in stale:
                quotes.append(book(te - 900_000, index + 1, "1998", "2000"))
            else:
                quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
        result = run(quotes, slots)
        hand_unknown = sum(1 for te in slots if result.diagnoses[te] != "OK")
        self.assertEqual(hand_unknown, 4)
        self.assertEqual(result.coverage_unknown, 4)
        self.assertEqual(result.coverage_considered, 88)
        self.assertEqual(Decimal(4) / Decimal(88) > Decimal("0.05"), False)
        self.assertEqual(result.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(result.alpha_evidence)

    def test_full_grid_five_unknown_is_data_blocked(self):
        slots = full_session_grid()
        stale = set(slots[:5])
        quotes = []
        for index, te in enumerate(slots):
            if te in stale:
                quotes.append(book(te - 900_000, index + 1, "1998", "2000"))
            else:
                quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
        result = run(quotes, slots)
        self.assertEqual(result.coverage_unknown, 5)
        self.assertEqual(result.coverage_considered, 88)
        self.assertGreater(Decimal(5) / Decimal(88), Decimal("0.05"))
        self.assertEqual(result.acceptance_label, "DATA_BLOCKED")
        self.assertFalse(result.alpha_evidence)

    def test_exact_five_percent_is_inside_and_above_is_blocked(self):
        slots = grid(1, 0, 5, 45)
        self.assertEqual(len(slots), 20)
        one = self._stale_prefix(slots, 1)
        two = self._stale_prefix(slots, 2)
        self.assertEqual(one.coverage_unknown, 1)
        self.assertEqual(one.coverage_considered, 20)
        self.assertEqual(Decimal(one.coverage_unknown) / Decimal(one.coverage_considered), Decimal("0.05"))
        self.assertEqual(one.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertEqual(two.coverage_unknown, 2)
        self.assertEqual(Decimal(two.coverage_unknown) / Decimal(20), Decimal("0.10"))
        self.assertEqual(two.acceptance_label, "DATA_BLOCKED")

    def test_zero_denominator_does_not_divide(self):
        empty = run([], [])
        self.assertEqual(empty.coverage_considered, 0)
        self.assertEqual(empty.coverage_unknown, 0)
        self.assertEqual(empty.attempt_total, 0)
        self.assertEqual(empty.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(empty.alpha_evidence)
        off = ms(1, 1)
        off_grid = run([], [off])
        self.assertEqual(off_grid.diagnoses[off], "OFF_GRID")
        self.assertEqual(off_grid.coverage_considered, 0)
        self.assertEqual(off_grid.acceptance_label, "INSUFFICIENT_SAMPLE")

    def test_late_missing_stale_and_disconnected_slots_stay_in_the_denominator(self):
        slots = grid(1, 0, 2, 0)
        self.assertEqual(len(slots), 5)
        missing, stale, late, disconnected, clean = slots
        quotes = [
            book(late - 900_000, 1, "1998", "2000", "1"),
            book(late - 30_000, 2, "1998", "2000", "3"),
            book(late - 5_000, 3, "1998", "2000", "3"),
        ]
        quotes[-1]["R"] = late + 5_000
        quotes.append(book(stale - 900_000, 4, "1998", "2000"))
        quotes.extend(slot_books(clean, 20, "2", "2", exit_bid_qty="2"))
        result = run(quotes, slots, disconnects=[Disconnect(disconnected - 100_000, disconnected - 50_000)])
        self.assertEqual(result.diagnoses[missing], "NO_ANCHOR")
        self.assertEqual(result.diagnoses[stale], "STALE")
        self.assertEqual(result.diagnoses[late], "LATE_MESSAGE")
        self.assertEqual(result.diagnoses[disconnected], "DISCONNECT")
        self.assertEqual(result.diagnoses[clean], "OK")
        hand_unknown = 4
        self.assertEqual(result.coverage_unknown, hand_unknown)
        self.assertEqual(result.coverage_considered, 5)
        self.assertEqual(result.acceptance_label, "DATA_BLOCKED")
        self.assertNotIn(missing, result.eligible)
        self.assertIn(clean, result.eligible)

    def _stale_prefix(self, slots, stale_count):
        quotes = []
        for index, te in enumerate(slots):
            if index < stale_count:
                quotes.append(book(te - 900_000, index + 1, "1998", "2000"))
            else:
                quotes.extend(slot_books(te, 1000 + index * 10, "2", "2", exit_bid_qty="2"))
        return run(quotes, slots)


class TestAttemptFailureGate(unittest.TestCase):
    def _nonzero(self, slots, fail_at):
        quotes = []
        quantity = 1
        for index, te in enumerate(slots):
            kind = fail_at.get(index)
            anchor = str(quantity)
            quantity += 1
            event = str(quantity)
            quantity += 1
            entry_bid = str(quantity)
            quantity += 1
            exit_bid = str(quantity)
            quantity += 1
            u0 = 1000 + index * 10
            if kind == "missing_entry":
                quotes.extend(slot_books(
                    te, u0, anchor, event, entry=False, exit_book=False,
                ))
            elif kind == "depth":
                quotes.extend(slot_books(
                    te, u0, anchor, event, entry_bid_qty=entry_bid, entry_ask_qty="0.001",
                    exit_bid_qty=exit_bid,
                ))
            elif kind == "gap":
                quotes.extend(slot_books(
                    te, u0, anchor, event, entry_bid_qty=entry_bid,
                    entry_prices=("2098", "2100"), exit_bid_qty=exit_bid,
                ))
            elif kind == "missing_exit":
                quotes.extend(slot_books(
                    te, u0, anchor, event, entry_bid_qty=entry_bid, exit_book=False,
                ))
            else:
                quotes.extend(slot_books(
                    te, u0, anchor, event, entry_bid_qty=entry_bid, exit_bid_qty=exit_bid,
                ))
        predictions = []
        if "funding" in fail_at.values():
            te = slots[next(i for i, kind in fail_at.items() if kind == "funding")]
            predictions = [te + 60_000]
        return run(quotes, slots, predictions=predictions)

    def test_each_failure_is_counted_and_not_imputed(self):
        slots = grid(6, 0, 6, 0)
        expectations = {
            "missing_entry": "MISSING_ENTRY",
            "depth": "UNFILLED_DEPTH",
            "gap": "ADVERSE_GAP",
            "missing_exit": "UNSCORABLE",
            "funding": "UNSCORABLE",
        }
        for kind, status in expectations.items():
            result = self._nonzero(slots, {0: kind})
            attempt = [item for item in result.attempts if item.path == "strategy"][0]
            self.assertEqual(attempt.status, status, kind)
            self.assertIsNone(attempt.P, kind)
            self.assertEqual(result.attempt_failures, 1)
            self.assertEqual(result.attempt_total, 1)
            if status == "UNSCORABLE":
                self.assertEqual(result.contributions["strategy"][slots[0]][0], "unscorable")
            else:
                self.assertEqual(result.contributions["strategy"][slots[0]], ("number", Decimal("0")))
            self.assertEqual(result.acceptance_label, "DATA_BLOCKED")

    def test_exact_failure_rate_boundary(self):
        slots = grid(1, 0, 5, 45)
        self.assertEqual(len(slots), 20)
        one = self._nonzero(slots, {0: "missing_entry"})
        self.assertEqual(one.attempt_failures, 1)
        self.assertEqual(one.attempt_total, 20)
        self.assertEqual(Decimal(1) / Decimal(20), Decimal("0.05"))
        self.assertFalse(one.failure_blocked)
        self.assertEqual(one.acceptance_label, "INSUFFICIENT_SAMPLE")
        self.assertFalse(one.alpha_evidence)
        two = self._nonzero(slots, {0: "missing_entry", 1: "depth"})
        self.assertEqual(two.attempt_failures, 2)
        self.assertEqual(two.attempt_total, 20)
        self.assertTrue(two.failure_blocked)
        self.assertEqual(two.acceptance_label, "DATA_BLOCKED")


class TestRandomPairing(unittest.TestCase):
    def test_paths_share_u_and_do_not_share_survival(self):
        slots = grid(8, 0, 8, 45)
        self.assertEqual(len(slots), 4)
        # Sealed seed on this four-slot U is short, long, short, long.
        # Slot 2 is the short random draw with positive OFI, so the thin
        # ask can block only that path.
        quotes = []
        quotes.extend(slot_books(slots[0], 10, "4", "4", exit_bid_qty="4"))
        quotes.extend(slot_books(slots[1], 20, "4", "4", exit_bid_qty="4"))
        quotes.extend(slot_books(
            slots[2], 30, "4", "8",
            exit_bid_qty="12", exit_ask_qty="0.001",
        ))
        quotes.extend(slot_books(slots[3], 40, "4", "8", entry=False, exit_book=False))
        first = run(quotes, slots)
        second = run(quotes, slots)
        self.assertEqual(feature_digest(first), feature_digest(second))
        self.assertEqual(fill_digest(first), fill_digest(second))
        self.assertEqual(
            [(item.path, item.status, item.P, item.S) for item in first.attempts],
            [(item.path, item.status, item.P, item.S) for item in second.attempts],
        )
        self.assertEqual(first.coverage_unknown, second.coverage_unknown)
        self.assertEqual(first.ofi, second.ofi)
        self.assertEqual(list(first.random_sides), first.eligible)
        stream = LCG(RANDOM_SIGN_SEED)
        for te in first.eligible:
            expected = 1 if stream.next() % 2 == 1 else -1
            self.assertEqual(first.random_sides[te], expected)
        strategy = {item.te: item for item in first.attempts if item.path == "strategy"}
        random_path = {item.te: item for item in first.attempts if item.path == "random"}
        self.assertEqual(strategy[slots[0]].status, "NO_TRADE")
        self.assertEqual(first.contributions["strategy"][slots[0]], ("number", Decimal("0")))
        self.assertEqual(random_path[slots[0]].status, "SCORED")
        self.assertEqual(random_path[slots[0]].side, -1)
        self.assertEqual(strategy[slots[2]].status, "SCORED")
        self.assertEqual(strategy[slots[2]].side, 1)
        self.assertNotEqual(strategy[slots[2]].P, 0)
        self.assertEqual(random_path[slots[2]].side, -1)
        self.assertEqual(random_path[slots[2]].status, "UNSCORABLE")
        self.assertEqual(first.contributions["random"][slots[2]][0], "unscorable")
        self.assertEqual(random_path[slots[3]].status, "ONE_POSITION")
        self.assertNotEqual(strategy[slots[3]].status, "ONE_POSITION")
        self.assertLessEqual(first.max_open["strategy"], 1)
        self.assertLessEqual(first.max_open["random"], 1)
        self.assertIn(slots[2], {item.te for item in first.scored_strategy})
        hand_excluded = 0
        hand_pairs = []
        for te in first.eligible:
            left = first.contributions["strategy"][te]
            right = first.contributions["random"][te]
            if left[0] != "number" or right[0] != "number":
                hand_excluded += 1
                continue
            hand_pairs.append(left[1] - right[1])
        self.assertEqual(first.baseline_counts["excluded"], hand_excluded)
        self.assertEqual(first.baseline_counts["paired"], len(hand_pairs))
        if hand_pairs:
            hand_mean = sum(hand_pairs, Decimal("0")) / Decimal(len(hand_pairs))
            self.assertEqual(first.baseline_mean, hand_mean)
        scored_times = {item.te for item in first.scored_strategy}
        for te in first.eligible:
            left = first.contributions["strategy"][te]
            right = first.contributions["random"][te]
            if left[0] == "number" and left[1] != 0 and right[0] != "number":
                self.assertIn(te, scored_times)
                self.assertGreater(hand_excluded, 0)
        self.assertIn(first.acceptance_label, ("INSUFFICIENT_SAMPLE", "DATA_BLOCKED"))
        self.assertFalse(first.alpha_evidence)
        self.assertNotIn("positive alpha", first.note)


if __name__ == "__main__":
    unittest.main()
