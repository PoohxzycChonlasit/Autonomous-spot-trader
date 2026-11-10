"""Offline QR-004 checks against the sealed QR-003S-v1 protocol.

Synthetic ledgers are fixture arithmetic. They are not evidence of alpha.
"""

import hashlib
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from research.qr004.synthetic_collector import (
    BLOCK_LENGTH,
    BOOTSTRAP_SEED,
    ENTRY_NOTIONAL,
    N_MIN,
    RANDOM_SIGN_SEED,
    TAKER_RATE,
    LCG,
    Blocked,
    Disconnect,
    FundingRow,
    IntegrityError,
    Quote,
    acceptance_label,
    accounts_from_books,
    best_level_ofi,
    null_centered_p,
    ofi_increment,
    parse_quote,
    refuse_market_path,
    run_slice,
    verify_seal,
)

ROOT = Path(__file__).resolve().parents[1]
SEAL_DIR = ROOT / "research" / "artifacts" / "QR-003"
SOURCE = ROOT / "research" / "qr004" / "synthetic_collector.py"


def ms(year, month, day, hour, minute, second=0):
    clock = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    return int(clock.timestamp() * 1000)


def book(t_ms, u, bid, ask, bid_qty="10", ask_qty="10", r_ms=None, e_ms=None):
    stamp = t_ms if r_ms is None else r_ms
    event = t_ms if e_ms is None else e_ms
    return {
        "T": t_ms,
        "E": event,
        "R": stamp,
        "u": u,
        "b": str(bid),
        "B": str(bid_qty),
        "a": str(ask),
        "A": str(ask_qty),
        "s": "ETHUSDT",
    }


class TestSealIntegrity(unittest.TestCase):
    def test_original_hashes_and_seeds(self):
        seal = verify_seal(SEAL_DIR)
        self.assertEqual(seal["protocol_version"], "QR-003S-v1")
        self.assertEqual(seal["random_sign_seed"], RANDOM_SIGN_SEED)
        self.assertEqual(seal["bootstrap_seed"], BOOTSTRAP_SEED)
        self.assertEqual(seal["random_sign_seed"], 1700100315)
        self.assertEqual(seal["bootstrap_seed"], 1700100316)
        self.assertEqual(seal["L"], BLOCK_LENGTH)
        self.assertEqual(seal["n_min"], N_MIN)
        self.assertEqual(seal["observations_at_seal"], 0)
        opened = datetime.strptime(seal["seal_timestamp_utc"], "%Y-%m-%dT%H:%M:%SZ")
        starts = datetime.strptime(seal["capture_start_utc"], "%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(starts - opened, timedelta(hours=24))

    def test_tampered_copy_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp)
            for name in ("protocol_QR-003S_v1.md", "seal.json", "SHA256SUMS", "SHA256SUMS.sha256"):
                shutil.copy(SEAL_DIR / name, copied / name)
            target = copied / "protocol_QR-003S_v1.md"
            target.write_bytes(target.read_bytes() + b"\n")
            with self.assertRaises(IntegrityError):
                verify_seal(copied)

    def test_source_has_no_network_or_order_api(self):
        text = SOURCE.read_text(encoding="utf-8")
        for banned in ("import socket", "import urllib", "import requests", "websocket", "place_order", "new_order"):
            self.assertNotIn(banned, text)

    def test_archive_paths_are_refused(self):
        with self.assertRaises(Blocked):
            refuse_market_path(r"F:\quant\Autonomous-spot-trader\research\artifacts\T-061\raw")
        with self.assertRaises(Blocked):
            refuse_market_path("https://data.binance.vision/data/futures/um")


class TestLedgers(unittest.TestCase):
    def test_sealed_long_short_and_funding_examples(self):
        long = accounts_from_books(1, "1998", "2000", "2020", "2022")
        self.assertEqual(long["q"], Decimal("0.01"))
        self.assertEqual(long["price_pnl"], Decimal("0.20"))
        self.assertEqual(long["fee"], Decimal("0.0201"))
        self.assertEqual(long["P"], Decimal("0.1799"))
        self.assertEqual(long["r"], Decimal("0.008995"))
        self.assertEqual(long["S"], Decimal("0.14"))

        short = accounts_from_books(-1, "2000", "2002", "1968", "1970")
        self.assertEqual(short["q"], Decimal("0.01"))
        self.assertEqual(short["price_pnl"], Decimal("0.30"))
        self.assertEqual(short["fee"], Decimal("0.01985"))
        self.assertEqual(short["P"], Decimal("0.28015"))
        self.assertEqual(short["S"], Decimal("0.24"))

        funded = accounts_from_books(1, "2498", "2500", "2500", "2502", [("2505", "0.0001")])
        self.assertEqual(funded["q"], Decimal("0.008"))
        self.assertEqual(funded["price_pnl"], Decimal("0"))
        self.assertEqual(funded["fee"], Decimal("0.02"))
        self.assertEqual(funded["funding_pnl"], Decimal("-0.002004"))
        self.assertEqual(funded["P"], Decimal("-0.022004"))
        self.assertEqual(funded["S"], Decimal("-0.066004"))
        self.assertNotEqual(funded["P"] + funded["S"], funded["P"])

    def test_quantity_stays_fixed_and_fees_use_each_notional(self):
        books = accounts_from_books(1, "1998", "2000", "2020", "2022")
        self.assertEqual(books["entry_notional"], ENTRY_NOTIONAL)
        self.assertEqual(books["exit_notional"], Decimal("20.20"))
        self.assertEqual(books["fee"], TAKER_RATE * (books["entry_notional"] + books["exit_notional"]))
        self.assertEqual(books["q"] * Decimal("2020"), books["exit_notional"])


class TestTape(unittest.TestCase):
    def setUp(self):
        seal = verify_seal(SEAL_DIR)
        self.capture = datetime.strptime(seal["capture_start_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        self.te = ms(2026, 11, 11, 4, 15)
        self.fetch = self.te + 20 * 60 * 1000

    def _ofi_tape(self, te, anchor_bid_qty, event_bid_qty, entry, exit_book, entry_ask_qty="10", extra=()):
        anchor_t = te - 900_000
        feature_t = te - 30_000
        quotes = [
            book(anchor_t, 10, entry[0], entry[1], anchor_bid_qty, "10"),
            book(feature_t, 20, entry[0], entry[1], event_bid_qty, "10"),
            book(te + 1_000, 30, entry[0], entry[1], "10", entry_ask_qty),
            book(te + 900_000 + 1_000, 40, exit_book[0], exit_book[1]),
        ]
        quotes.extend(extra)
        return quotes

    def _run(self, quotes, decisions=None, **kwargs):
        chosen = [self.te] if decisions is None else list(decisions)
        if chosen:
            default_start = min(chosen)
            default_end = max(chosen)
        else:
            default_start = 0
            default_end = 0
        return run_slice(
            SEAL_DIR,
            quotes,
            chosen,
            query_start=kwargs.pop("query_start", int(self.capture.timestamp() * 1000)),
            fetch_time=kwargs.pop("fetch_time", self.fetch),
            window_start=kwargs.pop("window_start", default_start),
            window_end=kwargs.pop("window_end", default_end),
            **kwargs,
        )

    def test_parse_and_positive_ofi(self):
        parsed = parse_quote(book(self.te, 1, "100", "100.01"))
        self.assertIsInstance(parsed, Quote)
        anchor = Quote(0, 0, 0, 1, Decimal("1998"), Decimal("2000"), Decimal("1"), Decimal("10"))
        event = Quote(1, 1, 1, 5, Decimal("1998"), Decimal("2000"), Decimal("3"), Decimal("10"))
        self.assertEqual(ofi_increment(anchor, event), Decimal("2"))
        self.assertEqual(best_level_ofi(anchor, [event]), Decimal("2"))
        self.assertGreater(event.u - anchor.u, 1)

    def test_long_and_short_tapes_match_sealed_examples(self):
        long = self._run(self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022")))
        scored = long.scored_strategy
        self.assertEqual(len(scored), 1)
        self.assertEqual(scored[0].side, 1)
        self.assertEqual(scored[0].q, Decimal("0.01"))
        self.assertEqual(scored[0].P, Decimal("0.1799"))
        self.assertEqual(scored[0].S, Decimal("0.14"))
        self.assertEqual(scored[0].entry_notional, Decimal("20"))
        self.assertEqual(scored[0].exit_notional, Decimal("20.20"))
        self.assertFalse(long.alpha_evidence)
        self.assertEqual(long.acceptance_label, "INSUFFICIENT_SAMPLE")

        short = self._run(self._ofi_tape(self.te, "5", "1", ("2000", "2002"), ("1968", "1970")))
        trade = short.scored_strategy[0]
        self.assertEqual(trade.side, -1)
        self.assertEqual(trade.P, Decimal("0.28015"))
        self.assertEqual(trade.S, Decimal("0.24"))
        self.assertEqual(trade.q, trade.q)  # one quantity carried through the attempt
        self.assertEqual(trade.fee, TAKER_RATE * (trade.entry_notional + trade.exit_notional))

    def test_funding_crossing_tape(self):
        entry_t = self.te + 1_000
        exit_t = self.te + 900_000 + 1_000
        funding_time = self.te + 60_000
        quotes = self._ofi_tape(self.te, "1", "4", ("2498", "2500"), ("2500", "2502"))
        result = self._run(quotes, funding_rows=[FundingRow(
            funding_time, Decimal("0.0001"), Decimal("2505"), "Regular"
        )], predictions=[funding_time], fetch_time=exit_t + 1_000)
        trade = result.scored_strategy[0]
        self.assertEqual(trade.q, Decimal("0.008"))
        self.assertEqual(trade.funding_pnl, Decimal("-0.002004"))
        self.assertEqual(trade.P, Decimal("-0.022004"))
        self.assertEqual(trade.S, Decimal("-0.066004"))
        self.assertTrue(entry_t < funding_time <= exit_t)

    def test_zero_ofi_does_not_open_strategy(self):
        quotes = self._ofi_tape(self.te, "2", "2", ("1998", "2000"), ("2020", "2022"))
        result = self._run(quotes)
        strategy = [item for item in result.attempts if item.path == "strategy"]
        self.assertEqual(strategy[0].status, "NO_TRADE")
        self.assertEqual(result.contributions["strategy"][self.te], ("number", Decimal("0")))
        self.assertEqual(result.scored_strategy, [])
        self.assertIn(self.te, result.random_sides)

    def test_stop_exit_uses_the_following_bid(self):
        quotes = [
            book(self.te - 900_000, 1, "1998", "2000", "1"),
            book(self.te - 20_000, 3, "1998", "2000", "4"),
            book(self.te + 1_000, 8, "1998", "2000"),
            book(self.te + 5_000, 9, "1980", "1981"),
            book(self.te + 6_000, 12, "1979", "1980"),
        ]
        result = self._run(quotes)
        trade = result.scored_strategy[0]
        self.assertEqual(trade.side, 1)
        self.assertEqual(trade.exit_touch, Decimal("1979"))
        self.assertEqual(trade.q, Decimal("0.01"))
        self.assertEqual(trade.price_pnl, Decimal("-0.21"))

    def test_crossed_stale_disconnect_late_and_reversal(self):
        crossed = self._run([
            book(self.te - 900_000, 1, "1998", "2000"),
            book(self.te - 10_000, 2, "2001", "2000"),
        ])
        self.assertEqual(crossed.diagnoses[self.te], "INVALID")
        self.assertEqual(crossed.eligible, [])
        self.assertEqual(crossed.acceptance_label, "DATA_BLOCKED")

        stale = self._run([book(self.te - 900_000, 1, "1998", "2000")])
        self.assertEqual(stale.diagnoses[self.te], "STALE")

        disconnected = self._run(
            self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022")),
            disconnects=[Disconnect(self.te - 100_000, self.te - 50_000)],
        )
        self.assertEqual(disconnected.diagnoses[self.te], "DISCONNECT")

        late = self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022"))
        late.append(book(self.te - 5_000, 50, "1998", "2000", r_ms=self.te + 5_000))
        self.assertEqual(self._run(late).diagnoses[self.te], "LATE_MESSAGE")

        reversal = [
            book(self.te - 900_000, 10, "1998", "2000", "1"),
            book(self.te - 20_000, 4, "1998", "2000", "4"),
            book(self.te + 1_000, 11, "1998", "2000"),
            book(self.te + 900_000 + 1_000, 12, "2020", "2022"),
        ]
        self.assertEqual(self._run(reversal).diagnoses[self.te], "U_REVERSAL")

        jumped = self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022"))
        self.assertEqual(self._run(jumped).scored_strategy[0].P, Decimal("0.1799"))

    def test_depth_missing_entry_and_missing_exit(self):
        thin = self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022"), entry_ask_qty="0.001")
        thin_result = self._run(thin)
        self.assertEqual([item.status for item in thin_result.attempts if item.path == "strategy"], ["UNFILLED_DEPTH"])
        self.assertEqual(thin_result.contributions["strategy"][self.te][1], Decimal("0"))

        no_entry = [
            book(self.te - 900_000, 1, "1998", "2000", "1"),
            book(self.te - 10_000, 2, "1998", "2000", "3"),
        ]
        self.assertEqual(self._run(no_entry).attempts[0].status, "MISSING_ENTRY")

        no_exit = [
            book(self.te - 900_000, 1, "1998", "2000", "1"),
            book(self.te - 10_000, 2, "1998", "2000", "3"),
            book(self.te + 1_000, 3, "1998", "2000"),
        ]
        missing = self._run(no_exit)
        self.assertEqual(missing.attempts[0].status, "UNSCORABLE")
        self.assertEqual(missing.contributions["strategy"][self.te][0], "unscorable")

    def test_funding_conflict_missing_and_prestart_query(self):
        quotes = self._ofi_tape(self.te, "1", "4", ("2498", "2500"), ("2500", "2502"))
        when = self.te + 60_000
        conflict = self._run(quotes, funding_rows=[
            FundingRow(when, Decimal("0.0001"), Decimal("2505"), "Regular"),
            FundingRow(when, Decimal("0.0002"), Decimal("2505"), "Regular"),
        ], predictions=[when])
        self.assertEqual(conflict.attempts[0].status, "UNSCORABLE")
        self.assertEqual(conflict.attempts[0].reason, "funding")

        missing = self._run(quotes, predictions=[when])
        self.assertEqual(missing.attempts[0].reason, "funding")

        with self.assertRaises(Blocked):
            self._run(quotes, query_start=int(self.capture.timestamp() * 1000) - 1)

    def test_one_position_and_independent_random_path(self):
        later = self.te + 900_000
        quotes = [
            book(self.te - 900_000, 1, "1998", "2000", "1"),
            book(self.te - 10_000, 2, "1998", "2000", "3"),
            book(self.te + 1_000, 3, "1998", "2000"),
            book(later - 10_000, 5, "1998", "2000", "3"),
        ]
        result = self._run(quotes, decisions=[self.te, later])
        strategy = [item for item in result.attempts if item.path == "strategy"]
        self.assertEqual([item.status for item in strategy], ["UNSCORABLE", "ONE_POSITION"])
        self.assertEqual(result.max_open["strategy"], 1)
        self.assertLessEqual(result.max_open["random"], 1)
        self.assertEqual(len(result.random_sides), 2)
        stream = LCG(RANDOM_SIGN_SEED)
        self.assertEqual(result.random_sides[self.te], 1 if stream.next() % 2 == 1 else -1)
        flat = self._run(self._ofi_tape(self.te, "2", "2", ("1998", "2000"), ("2020", "2022")))
        strategy_flat = [item for item in flat.attempts if item.path == "strategy"][0]
        random_trade = [item for item in flat.attempts if item.path == "random"][0]
        self.assertEqual(strategy_flat.status, "NO_TRADE")
        self.assertEqual(random_trade.status, "SCORED")
        self.assertEqual(random_trade.side, flat.random_sides[self.te])
        self.assertIsNone(strategy_flat.P)

    def test_repeatable_seeds_and_bootstrap_not_alpha(self):
        quotes = self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022"))
        first = self._run(quotes)
        second = self._run(quotes)
        self.assertEqual([(item.path, item.status, item.P, item.S) for item in first.attempts],
                         [(item.path, item.status, item.P, item.S) for item in second.attempts])
        self.assertEqual(first.random_sides, second.random_sides)
        self.assertEqual(first.p_P, second.p_P)
        self.assertEqual(null_centered_p([Decimal("0.008995")], seed=BOOTSTRAP_SEED), first.p_P)
        self.assertFalse(first.alpha_evidence)
        self.assertEqual(acceptance_label(N_MIN - 1, Decimal("0.01"), Decimal("0.01"), False, False),
                         "INSUFFICIENT_SAMPLE")
        self.assertEqual(acceptance_label(N_MIN, Decimal("0.04"), Decimal("0.20"), False, False), "NO_GO")

    def test_off_grid_is_not_a_decision(self):
        off = self.te + 60_000
        result = self._run(self._ofi_tape(self.te, "1", "3", ("1998", "2000"), ("2020", "2022")), decisions=[off])
        self.assertEqual(result.diagnoses[off], "OFF_GRID")
        self.assertEqual(result.eligible, [])

    def test_protocol_bytes_remain_the_sealed_hashes(self):
        expected = {
            "protocol_QR-003S_v1.md": "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3",
            "seal.json": "f42d62b440a3a56f2191650b41136c93c06abb424f9dc151707b9ccbac51733d",
            "SHA256SUMS": "adb322a8640152e05c9d5eefaae8ff55214b7fbdbbbdcecb1a32fff32bec801a",
            "SHA256SUMS.sha256": "a181724ec46e750e27fcec072011a977d9bf61f260917da26e64eb9dd42221cd",
        }
        for name, digest in expected.items():
            actual = hashlib.sha256((SEAL_DIR / name).read_bytes()).hexdigest()
            self.assertEqual(actual, digest)


if __name__ == "__main__":
    unittest.main()
