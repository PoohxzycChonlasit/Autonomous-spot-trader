"""(3) guard also blocks+counts os.startfile (Windows-only; faked on Linux) and os.spawn*; restores them."""
import os, sys, unittest
import tools.soak_replay as m

SPAWN_NAMES = ("spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe")


class G(unittest.TestCase):
    def setUp(self):
        self.fake = not hasattr(os, "startfile")
        if self.fake:
            os.startfile = lambda *a, **k: "ran"                       # stand-in so the guard path is exercised
        self.orig = {n: getattr(os, n) for n in ("startfile",) + SPAWN_NAMES if hasattr(os, n)}
        self.g = m.SocketGuard(); self.g.install()

    def tearDown(self):
        self.g.uninstall()
        if self.fake:
            del os.startfile

    def test_W1_startfile_blocked(self):
        with self.assertRaises(OSError):
            os.startfile("x.txt")
        self.assertEqual(self.g.by_kind.get("spawn"), 1)

    def test_W2_each_spawn_blocked(self):
        n = 0
        for name in SPAWN_NAMES:
            if hasattr(os, name):
                with self.assertRaises(OSError, msg=name):
                    getattr(os, name)(os.P_WAIT, sys.executable, sys.executable, "-c", "0")
                n += 1
        self.assertGreater(n, 0); self.assertEqual(self.g.by_kind.get("spawn"), n)

    def test_W3_restored(self):
        self.g.uninstall()
        for k, v in self.orig.items():
            self.assertIs(getattr(os, k), v, k)


if __name__ == "__main__":
    unittest.main()
