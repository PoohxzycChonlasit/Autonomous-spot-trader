"""(9) Windows-only skips: every skip carries the marker 'WINDOWS_SKIP' and is listed in docs/WINDOWS_TEST_SKIPS.md;
verifier, guard, risk, limits and G-gate tests are NEVER skipped; no test spawns the POSIX 'true' binary."""
import os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "WINDOWS_TEST_SKIPS.md")
FORBIDDEN = re.compile(r"(verify|guard|risk|limit|futures|test_runtime\.py|owner_flags|costs_limits|soak_runtime|"
                       r"reconcile|entry_equity|unverifiable|lock_attest|soak_config)", re.I)


def test_files():
    for d, _, fs in os.walk(os.path.join(ROOT, "tests")):
        for f in fs:
            if f.endswith(".py") and "legacy" not in d and f != "test_windows_skips.py":
                yield os.path.join(d, f)


def skips():
    out = []
    for p in test_files():
        src = open(p, encoding="utf-8").read()
        for m in re.finditer(r"WINDOWS_SKIP[^\n]*\n(?:\s*@[^\n]*\n)*\s*def (test_\w+)", src):
            out.append((os.path.relpath(p, ROOT).replace(os.sep, "/"), m.group(1)))
    return out


class W(unittest.TestCase):
    def test_S1_doc_lists_every_skip(self):
        self.assertTrue(os.path.exists(DOC), "docs/WINDOWS_TEST_SKIPS.md missing")
        doc = open(DOC, encoding="utf-8").read()
        found = skips()
        self.assertGreater(len(found), 0, "no WINDOWS_SKIP markers")
        for f, t in found:
            self.assertIn("%s::%s" % (f, t), doc)

    def test_S2_forbidden_categories_never_skipped(self):
        bad = [(f, t) for f, t in skips() if FORBIDDEN.search(f) or FORBIDDEN.search(t)]
        self.assertEqual(bad, [])

    def test_S3_no_posix_true_binary(self):
        hits = [p for p in test_files() if re.search(r"""(\[\s*["']true["']|os\.system\(\s*["']true["'])""",
                                                     open(p, encoding="utf-8").read())]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
