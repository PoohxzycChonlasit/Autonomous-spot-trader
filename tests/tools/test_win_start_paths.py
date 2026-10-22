"""START.json records the lock path actually used and the resolved data root; verifier FAILs if either is missing."""
import json, os, unittest
from unittest import mock
from tests.tools import test_soak_replay as R
import tools.soak_verify as V
from paperbot.runtime import funding_vision as F


class P(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self)

    def start(self):
        return json.load(open(os.path.join(self.out, "START.json")))

    def test_P1_lock_and_default_data_root_recorded(self):
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("PAPERBOT_DATA_ROOT", None)
            self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        s = self.start()
        self.assertEqual(s.get("heavy_jobs_lock_path"), self.lock)
        self.assertEqual(s.get("data_root"), F.default_data_root())
        self.assertEqual(s.get("funding_vision_dir_resolved"), os.path.join(F.default_data_root(), "artifacts/T-061/raw"))

    def test_P2_cli_data_root_recorded(self):
        root = "/workspace"                                     # same files, explicit flag
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("PAPERBOT_DATA_ROOT", None)
            self.assertEqual(self.run_(["--confirm-no-heavy-jobs", "--data-root", root]), 0)
        self.assertEqual(self.start().get("data_root"), root)
        self.assertEqual(self.start().get("data_root_source"), "--data-root")

    def test_P3_verifier_fails_if_missing(self):
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        p = os.path.join(self.out, "START.json")
        for k in ("heavy_jobs_lock_path", "data_root"):
            s = self.start(); s.pop(k, None); json.dump(s, open(p, "w"))
            f = V.verify(self.out, min_hours=0.5)["failures"]
            self.assertTrue(any(k in x for x in f), (k, f))
            os.remove(p); self.tearDown(); self.setUp(); self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)


if __name__ == "__main__":
    unittest.main()
