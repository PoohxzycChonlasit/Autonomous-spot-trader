"""Pre-registered #11: virtual_ledger (r1), virtual_ledger_r2 and futures research cannot be imported."""
import importlib, os, sys, unittest
import paperbot

ART = os.environ.get("PAPERBOT_ARTIFACTS", "/workspace/autonomous-ai-trading-team/artifacts")


class TestBannedImports(unittest.TestCase):
    def test_banned_even_if_on_path(self):
        p = os.path.join(ART, "T-041")
        sys.path.insert(0, p)
        try:
            for m in ("virtual_ledger", "virtual_ledger_r2", "paperbot.core.virtual_ledger_r2",
                      "research.futures_sim", "futures_sim"):
                sys.modules.pop(m, None)
                with self.assertRaises(ImportError, msg=m):
                    importlib.import_module(m)
        finally:
            sys.path.remove(p)

    def test_r3_importable_and_no_banned_files(self):
        importlib.import_module("paperbot.core.virtual_ledger_r3")
        root = os.path.dirname(paperbot.__file__)
        names = [f for _, _, fs in os.walk(root) for f in fs]
        self.assertNotIn("virtual_ledger.py", names)
        self.assertNotIn("virtual_ledger_r2.py", names)
