"""(7) heavy-jobs lock default: Linux /workspace/.heavy_jobs.lock (unchanged); Windows <work folder>\\.heavy_jobs.lock
(work folder = parent of the repo); PAPERBOT_HEAVY_LOCK env and --lock override both."""
import inspect, ntpath, os, unittest
from unittest import mock
import tools.soak_replay as m


class L(unittest.TestCase):
    def dl(self, **kw):
        f = getattr(m, "default_lock", None)
        self.assertIsNotNone(f, "no default_lock()")
        return f(**kw)

    def test_L1_linux_default_unchanged(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PAPERBOT_HEAVY_LOCK", None)
            self.assertEqual(self.dl(platform="linux"), "/workspace/.heavy_jobs.lock")

    def test_L2_windows_default_in_work_folder(self):
        os.environ.pop("PAPERBOT_HEAVY_LOCK", None)
        self.assertEqual(self.dl(platform="win32", repo=r"C:\Users\o\paperbot-soak\paperbot"),
                         ntpath.join(r"C:\Users\o\paperbot-soak", ".heavy_jobs.lock"))

    def test_L3_env_override(self):
        with mock.patch.dict(os.environ, {"PAPERBOT_HEAVY_LOCK": "/x/y.lock"}):
            self.assertEqual(self.dl(platform="win32"), "/x/y.lock"); self.assertEqual(self.dl(platform="linux"), "/x/y.lock")

    def test_L4_cli_default_uses_default_lock(self):
        self.assertIn("default_lock()", inspect.getsource(m.main))


if __name__ == "__main__":
    unittest.main()
