"""T-047: Binance Vision kline timestamp units (ms before 2025-01-01, us from 2025-01-01). Synthetic fixtures only."""
import os, tempfile, unittest
from paperbot.data import read_klines, klines_to_bars, KlineUnitError
from paperbot.validate import validate_series, DataError

H_MS = 3_600_000
DEC_31_23_MS = 1735686000000   # 2024-12-31 23:00 UTC
JAN_1_00_MS = 1735689600000    # 2025-01-01 00:00 UTC


def row(open_t, close_t, px=100):
    return "%d,%s,%s,%s,%s,1.5,%d,150.0,10,0.7,70.0,0\n" % (open_t, px, px + 1, px - 1, px, close_t)


def ms_rows(start_ms, n):
    return "".join(row(start_ms + i * H_MS, start_ms + (i + 1) * H_MS - 1) for i in range(n))


def us_rows(start_ms, n):
    return "".join(row((start_ms + i * H_MS) * 1000, (start_ms + (i + 1) * H_MS) * 1000 - 1) for i in range(n))


class TestKlineUnits(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def f(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w") as fh:
            fh.write(text)
        return p

    def test_a_microsecond_file_converts_to_ms(self):
        k = read_klines(self.f("jan.csv", us_rows(JAN_1_00_MS, 3)))
        self.assertEqual([x.open_time for x in k], [JAN_1_00_MS + i * H_MS for i in range(3)])
        self.assertEqual(k[0].close_time, JAN_1_00_MS + H_MS - 1)

    def test_a2_millisecond_file_unchanged(self):
        k = read_klines(self.f("dec.csv", ms_rows(DEC_31_23_MS, 1)))
        self.assertEqual(k[0].open_time, DEC_31_23_MS)

    def test_b_month_boundary_contiguous(self):
        dec = read_klines(self.f("dec.csv", ms_rows(DEC_31_23_MS - 2 * H_MS, 3)))
        jan = read_klines(self.f("jan.csv", us_rows(JAN_1_00_MS, 3)))
        k = dec + jan
        ts = [x.open_time for x in k]
        self.assertEqual([b - a for a, b in zip(ts, ts[1:])], [H_MS] * 5)
        bars = klines_to_bars(k)
        self.assertTrue(validate_series(bars, 3600))
        self.assertEqual(bars[3].ts, JAN_1_00_MS // 1000)

    def test_c_unknown_units_fail_closed(self):
        for t in (DEC_31_23_MS // 1000, DEC_31_23_MS * 10, DEC_31_23_MS * 1_000_000):  # s(10), 14, 19 digits
            with self.assertRaises(KlineUnitError):
                read_klines(self.f("bad%d.csv" % t, row(t, t + 1)))

    def test_d_mixed_units_in_file_fail_closed(self):
        text = ms_rows(DEC_31_23_MS, 1) + us_rows(JAN_1_00_MS, 1)
        with self.assertRaises(KlineUnitError):
            read_klines(self.f("mixed.csv", text))

    def test_e_gap_and_order_still_fail_after_conversion(self):
        gap = read_klines(self.f("gap.csv", us_rows(JAN_1_00_MS, 1) + us_rows(JAN_1_00_MS + 2 * H_MS, 1)))
        with self.assertRaises(DataError) as c:
            validate_series(klines_to_bars(gap), 3600)
        self.assertEqual(c.exception.kind, "MISSING_BAR")
        ooo = read_klines(self.f("ooo.csv", us_rows(JAN_1_00_MS + H_MS, 1) + us_rows(JAN_1_00_MS, 1)))
        with self.assertRaises(DataError) as c:
            validate_series(klines_to_bars(ooo), 3600)
        self.assertEqual(c.exception.kind, "OUT_OF_ORDER")
        # ms file appended to us-converted file with overlap -> duplicate
        dup = read_klines(self.f("u.csv", us_rows(JAN_1_00_MS, 1))) + read_klines(self.f("m.csv", ms_rows(JAN_1_00_MS, 1)))
        with self.assertRaises(DataError) as c:
            validate_series(klines_to_bars(dup), 3600)
        self.assertEqual(c.exception.kind, "DUPLICATE_TS")

    def test_f_close_time_unit_consistent(self):
        o = JAN_1_00_MS * 1000
        with self.assertRaises(KlineUnitError):   # us open, ms close
            read_klines(self.f("c1.csv", row(o, JAN_1_00_MS + H_MS - 1)))
        with self.assertRaises(KlineUnitError):   # ms open, us close
            read_klines(self.f("c2.csv", row(JAN_1_00_MS, o + H_MS * 1000 - 1)))
        with self.assertRaises(KlineUnitError):   # close not after open
            read_klines(self.f("c3.csv", row(o, o - 1)))


if __name__ == "__main__":
    unittest.main()
