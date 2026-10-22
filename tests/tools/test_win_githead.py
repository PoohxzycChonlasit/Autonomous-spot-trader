"""(8) git_head falls back to <repo>/COMMIT (40 hex) when git is missing or not a git checkout."""
import inspect, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
import tools.soak_replay as m

SHA = "fe458977b0a1b287976a816d3a09312913203f76"


class H(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.assertIn("repo", inspect.signature(m.git_head).parameters, "git_head(repo=...) missing")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_H1_git_missing_uses_commit_file(self):
        open(os.path.join(self.d, "COMMIT"), "w").write(SHA + "\r\n")
        with mock.patch.object(m.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.assertEqual(m.git_head(repo=self.d), SHA)

    @unittest.skipIf(sys.platform == "win32" and not shutil.which("git"), "WINDOWS_SKIP: needs a git binary")
    def test_H2_not_a_checkout_uses_commit_file(self):
        open(os.path.join(self.d, "COMMIT"), "w").write(SHA)
        self.assertEqual(m.git_head(repo=self.d), SHA)             # real git: exits 128 -> empty stdout

    def test_H3_bad_commit_file_is_none(self):
        open(os.path.join(self.d, "COMMIT"), "w").write("not-a-sha")
        with mock.patch.object(m.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.assertIsNone(m.git_head(repo=self.d))

    @unittest.skipIf(not (shutil.which("git") and os.path.exists(os.path.join(m.REPO, ".git"))), "WINDOWS_SKIP: needs git binary AND a .git checkout (kit is git-archive)")
    def test_H4_real_checkout_prefers_git(self):
        self.assertEqual(m.git_head(repo=m.REPO), subprocess.run(["git", "-C", m.REPO, "rev-parse", "HEAD"],
                                                                 capture_output=True, text=True).stdout.strip())

    def test_H5_no_checkout_commit_file_real_subprocess(self):
        # never skipped: whether or not git is installed, a dir without .git must fall back to COMMIT
        open(os.path.join(self.d, "COMMIT"), "w").write(SHA + "\n")
        self.assertEqual(m.git_head(repo=self.d), SHA)

    def test_H6_no_checkout_no_commit_file_is_none(self):
        self.assertIsNone(m.git_head(repo=self.d))


if __name__ == "__main__":
    unittest.main()
