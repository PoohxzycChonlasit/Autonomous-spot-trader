"""(5) atomic_write: directory fsync skipped on Windows ONLY; file fsync + os.replace kept on both."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
from paperbot.runtime import journal as J


class F(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.p = os.path.join(self.d, "snap.json")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_with(self, windows):
        calls = {"fsync": 0, "replace": 0, "dir_open": 0}
        real_fsync, real_replace, real_open = os.fsync, os.replace, os.open

        def fsync(fd):
            calls["fsync"] += 1; return real_fsync(fd)

        def replace(a, b):
            calls["replace"] += 1; self.assertTrue(os.path.exists(a)); return real_replace(a, b)

        def dopen(path, flags, *a):
            if os.path.isdir(path):
                calls["dir_open"] += 1
                if windows:
                    raise PermissionError(13, "Access is denied (directory)")
            return real_open(path, flags, *a)
        self.assertTrue(hasattr(J, "IS_WINDOWS"), "journal has no IS_WINDOWS switch")
        with mock.patch.object(J, "IS_WINDOWS", windows), mock.patch.object(J.os, "fsync", fsync), \
                mock.patch.object(J.os, "replace", replace), mock.patch.object(J.os, "open", dopen):
            J.atomic_write(self.p, '{"a":1}')
        self.assertEqual(open(self.p, encoding="utf-8").read(), '{"a":1}')
        self.assertFalse(os.path.exists(self.p + ".tmp"))
        return calls

    @unittest.skipIf(sys.platform == "win32", "WINDOWS_SKIP: opens a directory with os.open (impossible on Windows); F2 covers Windows")
    def test_F1_linux_keeps_dir_fsync(self):
        self.assertEqual(self.run_with(False), {"fsync": 2, "replace": 1, "dir_open": 1})

    def test_F2_windows_skips_dir_fsync_only(self):
        self.assertEqual(self.run_with(True), {"fsync": 1, "replace": 1, "dir_open": 0})

    def test_F3_module_flag_matches_platform(self):
        self.assertIs(getattr(J, "IS_WINDOWS", None), os.name == "nt")


if __name__ == "__main__":
    unittest.main()
