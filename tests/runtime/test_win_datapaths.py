"""(6) funding paths are data-root relative; ONLY those two values changed in both configs (all other bytes identical
to fe45897); data root = PAPERBOT_DATA_ROOT / --data-root, default /workspace (Linux) or <work folder>\\data (Windows)."""
import difflib, json, ntpath, os, shutil, subprocess, sys, unittest
from unittest import mock
from paperbot.runtime import funding_vision as F

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFGS = ("paperbot/runtime/runtime_config.json", "tools/soak_runtime_config.json")
NEW = {"funding_vision_dir": "artifacts/T-061/raw", "funding_vision_sha256sums": "artifacts/T-061/SHA256SUMS"}


def old(path):
    return subprocess.run(["git", "-C", REPO, "show", "fe458977b0a1b287976a816d3a09312913203f76:" + path],
                          capture_output=True, text=True, check=True).stdout


class D(unittest.TestCase):
    def test_D1_values_relative(self):
        for p in CFGS:
            c = json.load(open(os.path.join(REPO, p)))
            self.assertEqual({k: c.get(k) for k in NEW}, NEW, p)

    @unittest.skipIf(not (shutil.which("git") and os.path.exists(os.path.join(REPO, ".git"))), "WINDOWS_SKIP: needs git binary AND a .git checkout (git show fe45897); git-archive kit has no .git")
    def test_D2_only_two_lines_changed(self):
        for p in CFGS:
            a, b = old(p).splitlines(), open(os.path.join(REPO, p)).read().splitlines()
            ch = [l for l in difflib.unified_diff(a, b, lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
            self.assertEqual(len(ch), 4, (p, ch))
            self.assertTrue(all(("funding_vision_dir" in l or "funding_vision_sha256sums\"" in l) for l in ch), ch)

    def test_D3_resolve(self):
        self.assertTrue(hasattr(F, "resolve_data_path"), "no resolve_data_path")
        with mock.patch.dict(os.environ, {"PAPERBOT_DATA_ROOT": "/d/root"}):
            self.assertEqual(F.resolve_data_path("artifacts/T-061/raw"), os.path.join("/d/root", "artifacts/T-061/raw"))
            self.assertEqual(F.resolve_data_path("/abs/x"), "/abs/x")

    def test_D4_default_roots(self):
        self.assertTrue(hasattr(F, "default_data_root"), "no default_data_root")
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("PAPERBOT_DATA_ROOT", None)
            self.assertEqual(F.default_data_root(platform="linux"), "/workspace")
            self.assertEqual(F.default_data_root(platform="win32", repo=r"C:\U\o\paperbot-soak\paperbot"),
                             ntpath.join(r"C:\U\o\paperbot-soak", "data"))

    def test_D5_linux_default_resolves_to_original_location(self):
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("PAPERBOT_DATA_ROOT", None)
            if not hasattr(F, "resolve_data_path"):
                self.fail("no resolve_data_path")
            got = F.resolve_data_path(NEW["funding_vision_dir"])
            self.assertEqual(got, os.path.join(F.default_data_root(), NEW["funding_vision_dir"]))
            if not sys.platform.startswith("win"):
                self.assertEqual(got, "/workspace/artifacts/T-061/raw")


if __name__ == "__main__":
    unittest.main()
