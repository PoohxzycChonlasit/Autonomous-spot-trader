"""Pre-registered #1: the 63 existing T-040/T-041/T-043 tests pass against the COPIED core.
Each suite runs in a subprocess in a temp dir holding the paperbot/core copies + the verbatim legacy test
files (tests/legacy/). T-041's suites also need the BANNED virtual_ledger r1/r2: those are copied read-only
from the artifacts dir into the temp dir only (never into paperbot/); they remain banned for the bot.
Skipped (before running anything) if any required banned artifact is missing; the reason names every missing path.
ARTIFACTS = PAPERBOT_ARTIFACTS, else /workspace/autonomous-ai-trading-team/artifacts (POSIX) or <data root>\\legacy_artifacts
(Windows). The suites run via a bootstrap that puts the temp dir on sys.path explicitly: the Python embeddable
distribution ignores PYTHONPATH and does not add the cwd (python3X._pth), which caused the Windows ImportError."""
import hashlib, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORE = os.path.join(ROOT, "paperbot", "core")
if os.environ.get("PAPERBOT_ARTIFACTS"):
    ART = os.environ["PAPERBOT_ARTIFACTS"]
elif sys.platform.startswith("win"):
    from paperbot.runtime.funding_vision import default_data_root
    ART = os.path.join(default_data_root(), "artifacts")
else:
    ART = "/workspace/autonomous-ai-trading-team/artifacts"
# pinned = the T-041 SHA256SUMS / SHA256SUMS_r2 entries; a present-but-different file FAILS (never skips)
PIN = {"virtual_ledger.py": "d5b4b0081f36ecadfb8c2ade73ae04f1ac9e6d939b463803552321b427d21365",
       "virtual_ledger_r2.py": "afde06e082d4837a406b31aa531a8e9eb57eec55e31253a24b59706908889ec9"}
BOOT = "import sys; sys.path.insert(0, sys.argv.pop(1)); import unittest; unittest.main(module=None)"
SUITES = [("T-040", "lifecycle_v3", ["test_repro", "test_t040"], [], 11),
          ("T-041", "lifecycle_v4", ["test_repro", "test_t041", "test_t041_r2"],
           ["virtual_ledger.py", "virtual_ledger_r2.py"], 45),
          ("T-043", "lifecycle_v4", ["test_t043"], [], 7)]


class TestLegacySuites(unittest.TestCase):
    def test_63_legacy_tests_pass_on_copied_core(self):
        missing = [os.path.join(ART, a, f) for a, _, _, banned, _ in SUITES for f in banned
                   if not os.path.exists(os.path.join(ART, a, f))]
        missing += [os.path.join(HERE, "legacy", a, m + ".py") for a, _, mods, _, _ in SUITES for m in mods
                    if not os.path.exists(os.path.join(HERE, "legacy", a, m + ".py"))]
        if missing:
            self.skipTest("legacy artifacts missing: " + ", ".join(missing))
        total = 0
        for art, lc, mods, banned, expect in SUITES:
            with tempfile.TemporaryDirectory() as d:
                for f in ("lifecycle_v3.py", "lifecycle_v4.py", "virtual_ledger_r3.py"):
                    shutil.copy(os.path.join(CORE, f), d)
                for f in os.listdir(os.path.join(HERE, "legacy", art)):
                    shutil.copy(os.path.join(HERE, "legacy", art, f), d)
                for f in banned:
                    p = os.path.join(ART, art, f)
                    self.assertEqual(hashlib.sha256(open(p, "rb").read()).hexdigest(), PIN[f], p)
                    shutil.copy(p, d)
                env = dict(os.environ, LIFECYCLE_MODULE=lc, LEDGER_MODULE="virtual_ledger_r3",
                           PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=d)
                if art == "T-041":
                    env["LEDGER_MODULE"] = "virtual_ledger_r2"
                p = subprocess.run([sys.executable, "-c", BOOT, d, "-v"] + mods, cwd=d, env=env,
                                   capture_output=True, text=True, timeout=600)
                m = re.search(r"Ran (\d+) test", p.stderr)
                self.assertEqual(p.returncode, 0, art + "\n" + p.stderr[-3000:])
                self.assertEqual(int(m.group(1)), expect, art)
                total += int(m.group(1))
        self.assertEqual(total, 63)
