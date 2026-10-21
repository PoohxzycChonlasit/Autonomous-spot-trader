"""Pre-registered #5 (test_stale_data_fail_closed, test_gap_or_bad_ohlc_rejected) + ADDED data ordering checks."""
import unittest
from paperbot.data import synthetic_bars, Bar
from paperbot.validate import validate_series, DataError, check_fresh
from decimal import Decimal as D

IV = 60


class TestValidation(unittest.TestCase):
    def setUp(self):
        self.b = synthetic_bars(1, 20, interval=IV)

    def kind(self, bars, now=None):
        with self.assertRaises(DataError) as c:
            validate_series(bars, IV, now)
        return c.exception.kind

    def test_clean_series_ok(self):
        self.assertTrue(validate_series(self.b, IV, self.b[-1].ts + IV))

    def test_stale_data_fail_closed(self):
        self.assertEqual(self.kind(self.b, self.b[-1].ts + IV + 2 * IV + 1), "STALE")
        check_fresh(self.b[-1], self.b[-1].ts + IV + 2 * IV, IV)   # boundary: exactly 2x is not stale

    def test_gap_or_bad_ohlc_rejected(self):
        self.assertEqual(self.kind(self.b[:5] + self.b[6:]), "MISSING_BAR")
        x = self.b[3]
        bad = self.b[:3] + [x._replace(high=x.low - 1)] + self.b[4:]
        self.assertEqual(self.kind(bad), "BAD_OHLC")
        bad = self.b[:3] + [x._replace(low=D("0"))] + self.b[4:]
        self.assertEqual(self.kind(bad), "BAD_OHLC")

    # ---- ADDED: ordering checks ----
    def test_duplicate_timestamp(self):
        self.assertEqual(self.kind(self.b[:5] + [self.b[4]] + self.b[5:]), "DUPLICATE_TS")

    def test_out_of_order(self):
        self.assertEqual(self.kind(self.b[:5] + [self.b[3]] + self.b[5:]), "OUT_OF_ORDER")
        b = list(self.b); b[5], b[6] = b[6], b[5]   # swapped pair is also rejected (first seen as a gap)
        self.assertIn(self.kind(b), ("MISSING_BAR", "OUT_OF_ORDER"))

    def test_future_incomplete_bar(self):
        self.assertEqual(self.kind(self.b, self.b[-1].ts + IV - 1), "FUTURE_BAR")

    def test_misaligned(self):
        b = [self.b[0]._replace(ts=self.b[0].ts + 1)]
        self.assertEqual(self.kind(b), "MISALIGNED")

    def test_synthetic_deterministic(self):
        self.assertEqual(synthetic_bars(9, 50), synthetic_bars(9, 50))
        self.assertNotEqual(synthetic_bars(9, 50), synthetic_bars(10, 50))
