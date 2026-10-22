"""USD-M futures Binance Vision klines carry ONE exact header row and 13-digit ms timestamps. The loader skips exactly
that header (first non-empty row, exact column list) and still fails closed on any other non-integer row."""
import calendar, os, shutil, tempfile, unittest
from paperbot.data import read_klines, klines_to_bars, KlineUnitError

HDR = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore"
FUT_NAME = "ETHUSDT-15m-2026-09.zip"


def fut_candidates():
    """Data-root relative (same root as P2 / --data-root: PAPERBOT_DATA_ROOT, else F.default_data_root()):
    1) <root>/bars/<zip>  (kit layout; Windows default <work folder>\\data\\bars\\<zip>)
    2) <root>/artifacts/T-065-cksum/<zip>  (box layout; Linux root /workspace)."""
    from paperbot.runtime.funding_vision import default_data_root
    root = os.environ.get("PAPERBOT_DATA_ROOT") or default_data_root()
    return [os.path.join(root, "bars", FUT_NAME), os.path.join(root, "artifacts", "T-065-cksum", FUT_NAME)]
FUT_SHA = "1dc572ea53979b37c55d950b2a8ad337eb3846cdcfd85864a609c70c526d934a"


def row(o):
    return "%d,2466.52,2472.72,2464.32,2471.18,19853.482,%d,1,1,1,1,0" % (o * 1000, o * 1000 + 899999)


class K(unittest.TestCase):
    def w(self, lines):
        fd, p = tempfile.mkstemp(suffix=".csv"); os.close(fd)
        open(p, "w", newline="").write("\n".join(lines) + "\n"); self.addCleanup(os.remove, p); return p

    def test_K1_header_skipped_ms(self):
        t = 1788220800
        try:
            k = read_klines(self.w([HDR, row(t), row(t + 900)]))
        except KlineUnitError as e:
            self.fail("header row not accepted: %s" % e)
        self.assertEqual([x.open_time for x in k], [t * 1000, (t + 900) * 1000])
        self.assertEqual([b.ts for b in klines_to_bars(k)], [t, t + 900])

    def test_K2_header_not_first_row_fails(self):
        with self.assertRaises(KlineUnitError):
            read_klines(self.w([row(1788220800), HDR, row(1788221700)]))

    def test_K3_unknown_header_fails(self):
        with self.assertRaises(KlineUnitError):
            read_klines(self.w([HDR.replace("ignore", "x"), row(1788220800)]))

    def test_K4_two_headers_fail(self):
        with self.assertRaises(KlineUnitError):
            read_klines(self.w([HDR, HDR, row(1788220800)]))

    def test_K5_real_usdm_file_in_runner_window(self):            # never skipped: missing file or bad sha FAILS
        import hashlib, tools.soak_replay as m
        found = [p for p in fut_candidates() if os.path.isfile(p)]
        self.assertTrue(found, "T-065 USD-M futures zip missing; looked in: " + ", ".join(fut_candidates()))
        FUT = found[0]
        self.assertEqual(hashlib.sha256(open(FUT, "rb").read()).hexdigest(), FUT_SHA)
        ws = calendar.timegm((2026, 9, 27, 22, 0, 0)); d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        try:
            b = m.load_bars(FUT, d, ws, ws + 28 * 3600)               # runner rule: ws <= open, open+900 <= we
        except KlineUnitError as e:
            self.fail("USD-M file not loadable: %s" % e)
        ot = [x["open_time"] for x in b]
        self.assertEqual(len(ot), 112); self.assertEqual(ot[0], ws); self.assertEqual(ot[-1], ws + 111 * 900)
        self.assertEqual(ot, list(range(ws, ws + 112 * 900, 900)))


if __name__ == "__main__":
    unittest.main()
