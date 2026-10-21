"""(D) soak config pinned: committed file listed in SHA256SUMS; START.json records its sha; verifier FAILs if the
config actually used differs from the pin; runner refuses if the committed file drifts from the pin."""
import hashlib, json, os, shutil, tempfile, unittest
from tests.tools import test_soak_replay as R

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = "tools/soak_runtime_config.json"


def pinned():
    for l in open(os.path.join(REPO, "SHA256SUMS")):
        h, n = l.split()
        if n == REL:
            return h
    return None


class C(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self)
        import tools.soak_replay as m; self.m = m

    def test_C1_listed_in_sha256sums(self):
        self.assertIsNotNone(pinned(), "soak config not in SHA256SUMS")
        self.assertEqual(hashlib.sha256(open(os.path.join(REPO, REL), "rb").read()).hexdigest(), pinned())

    def test_C2_only_difference_is_unknown_order_terminal(self):
        p = os.path.join(REPO, REL); self.assertTrue(os.path.exists(p), "no committed soak config")
        s = json.load(open(p)); b = json.load(open(os.path.join(REPO, "paperbot/runtime/runtime_config.json")))
        self.assertIs(s.pop("unknown_order_terminal"), True); b.pop("unknown_order_terminal")
        s.pop("_soak_note", None); self.assertEqual(s, b)

    def test_C3_start_records_pinned_and_used_sha(self):
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        st = json.load(open(os.path.join(self.out, "START.json")))
        self.assertEqual(st.get("soak_config_pinned_sha256"), pinned())
        self.assertEqual(st.get("soak_config_sha256"), pinned())

    def test_C4_verifier_fails_if_used_config_differs(self):
        import tools.soak_verify as V
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        st = json.load(open(os.path.join(self.out, "START.json")))
        with open(st["soak_config"], "a") as f:
            f.write(" ")
        r = V.verify(self.out, min_hours=0.5)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("soak config sha" in x for x in r["failures"]), r["failures"])

    def test_C5_runner_refuses_if_committed_config_drifts(self):
        d = tempfile.mkdtemp(dir=self.d); p = os.path.join(d, "soak_runtime_config.json")
        src = os.path.join(REPO, REL)
        open(p, "w").write((open(src).read() if os.path.exists(src) else "{}") + " ")
        old = getattr(self.m, "SOAK_CONFIG", None); self.m.SOAK_CONFIG = p
        try:
            self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 2)
        finally:
            self.m.SOAK_CONFIG = old


if __name__ == "__main__":
    unittest.main()
