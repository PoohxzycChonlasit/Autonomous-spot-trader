"""(1) boot identifier: Linux keeps /proc boot_id; Windows = boot instant (now - GetTickCount64), via injected
platform/tick/now. (2) verifier FAILs when boot_id is None or changes (Windows ids compared with 120 s tolerance)."""
import inspect, json, os, sys, unittest
import tools.soak_replay as m
import tools.soak_verify as V
from tests.tools import test_soak_replay as R


class Boot(unittest.TestCase):
    def call(self, **kw):
        if set(kw) - set(inspect.signature(m.read_boot_id).parameters):
            self.fail("read_boot_id has no platform/tick/now injection")
        return m.read_boot_id(**kw)

    @unittest.skipIf(sys.platform == "win32", "WINDOWS_SKIP: reads /proc (Linux-only); Windows path covered by B2-B4 + B5")
    def test_B1_linux_proc_boot_id(self):
        self.assertEqual(self.call(platform="linux"), open("/proc/sys/kernel/random/boot_id").read().strip())

    def test_B2_windows_boot_instant(self):
        now = 1790553600.4                                     # 2026-09-28T00:00:00Z
        b = self.call(platform="win32", tick_ms=3600 * 1000 + 250, now=now)
        self.assertEqual(b, "win-boot:%d" % (1790553600 - 3600))

    def test_B3_windows_stable_across_calls(self):
        a = self.call(platform="win32", tick_ms=10_000_000, now=1790553600.0)
        b = self.call(platform="win32", tick_ms=10_060_400, now=1790553660.9)   # 60 s later, sub-second jitter
        self.assertTrue(V.same_boot(a, b), (a, b))

    def test_B4_windows_tick_failure_is_none(self):
        self.assertIsNone(self.call(platform="win32", tick_ms=None, now=1790553600.0))

    @unittest.skipUnless(sys.platform == "win32", "Windows-only live check")
    def test_B5_windows_live_boot_id(self):
        b = m.read_boot_id(); self.assertTrue(b and b.startswith("win-boot:"), b)


class VerifyBoot(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self)

    def rewrite_boot(self, start_val, end_val):
        for n, v in (("START.json", start_val), ("END.json", end_val)):
            p = os.path.join(self.out, n); o = json.load(open(p)); o["boot_id"] = v; json.dump(o, open(p, "w"))

    def fails(self, word):
        f = V.verify(self.out, min_hours=0.5)["failures"]
        self.assertTrue(any(word in x for x in f), f)

    def test_V1_boot_none_fails(self):
        argv = ["--state", self.out, "--window-start", "2026-09-27T22:00:00Z", "--hours", "0.5", "--bars", self.zip,
                "--lock", self.lock, "--confirm-no-heavy-jobs"]
        self.assertEqual(R.mod().main(argv, wall=lambda: self.f.w, mono=lambda: self.f.m, sleep=self.f.sleep,
                                      isatty=lambda fd: False, boot_id=lambda: None), 0)   # boot id unavailable throughout
        self.fails("boot id")

    def test_V2_boot_change_fails(self):
        self.run_(["--confirm-no-heavy-jobs"]); self.rewrite_boot("boot-x", "boot-y"); self.fails("boot id")

    def test_V3_windows_boot_jitter_ok_large_change_fails(self):
        self.assertTrue(hasattr(V, "same_boot"), "verifier has no same_boot")
        self.assertTrue(V.same_boot("win-boot:1000", "win-boot:1090"))
        self.assertFalse(V.same_boot("win-boot:1000", "win-boot:5000"))
        self.assertFalse(V.same_boot(None, None)); self.assertFalse(V.same_boot("a", "b")); self.assertTrue(V.same_boot("a", "a"))


if __name__ == "__main__":
    unittest.main()
