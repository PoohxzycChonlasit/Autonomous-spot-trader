"""(B) START.json records heavy_jobs_lock_present (bool, checked at launch) + a self-attestation note."""
import json, os, unittest
from tests.tools import test_soak_replay as R


class B(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self)

    def test_B1_lock_flag_and_attestation(self):
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        s = json.load(open(os.path.join(self.out, "START.json")))
        self.assertIs(s.get("heavy_jobs_lock_present"), False)
        self.assertEqual(s.get("heavy_jobs_lock_path"), self.lock)
        self.assertIs(s.get("confirm_no_heavy_jobs"), True)
        note = s.get("heavy_jobs_attestation") or ""
        self.assertIn("self-attest", note); self.assertIn("not independently verified", note)

    def test_B2_verifier_fails_if_lock_flag_missing_or_true(self):
        import tools.soak_verify as V
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        p = os.path.join(self.out, "START.json")
        for val in (None, True):
            s = json.load(open(p))
            if val is None:
                s.pop("heavy_jobs_lock_present", None)
            else:
                s["heavy_jobs_lock_present"] = True
            json.dump(s, open(p, "w"))
            r = V.verify(self.out, min_hours=0.5)
            self.assertNotEqual(r["verdict"], "PASS", val)
            self.assertTrue(any("heavy" in f for f in r["failures"]), (val, r["failures"]))


if __name__ == "__main__":
    unittest.main()
