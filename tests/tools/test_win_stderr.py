"""(4) refusal path must not crash when sys.stderr is None (pythonw.exe)."""
import os, sys, unittest
from tests.tools import test_soak_replay as R


class E(unittest.TestCase):
    run_ = R.T.run_
    tearDown = R.T.tearDown

    def setUp(self):
        R.T.setUp(self)

    def test_E1_refusal_with_stderr_none(self):
        old = sys.stderr; sys.stderr = None
        try:
            rc = self.run_([])                                   # no --confirm-no-heavy-jobs -> refusal
        except Exception as e:                                   # noqa: BLE001
            rc = e
        finally:
            sys.stderr = old
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.exists(os.path.join(self.out, "START.json")))


if __name__ == "__main__":
    unittest.main()


class E2(E):
    def test_E2_stdout_and_stderr_none_and_argparse_error(self):
        so, se = sys.stdout, sys.stderr; sys.stdout = sys.stderr = None
        try:
            r1 = self.run_([])
            try:
                r2 = R.mod().main(["--hours", "1"])              # argparse error (missing required args)
            except SystemExit as e:
                r2 = e.code
        except Exception as e:                                   # noqa: BLE001
            r1 = r2 = e
        finally:
            sys.stdout, sys.stderr = so, se
        self.assertEqual((r1, r2), (2, 2))
