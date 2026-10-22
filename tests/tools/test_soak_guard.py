"""(A) network/spawn guard: REAL attempts (connect, DNS, subprocess spawn) are blocked AND counted; restored after."""
import os, socket, subprocess, sys, unittest
import tools.soak_replay as m


class A(unittest.TestCase):
    def setUp(self):
        self.g = m.SocketGuard(); self.g.install()

    def tearDown(self):
        self.g.uninstall()

    def blocked(self, fn, kind):
        n = self.g.attempts
        with self.assertRaises(OSError):
            fn()
        self.assertEqual(self.g.attempts, n + 1, kind)
        self.assertEqual(getattr(self.g, "by_kind", {}).get(kind, 0) >= 1, True, "not counted as %s" % kind)

    def test_A1_connect(self):
        self.blocked(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("127.0.0.1", 9)), "connect")

    def test_A2_create_connection(self):
        self.blocked(lambda: socket.create_connection(("127.0.0.1", 9), timeout=1), "connect")

    def test_A3_getaddrinfo(self):
        self.blocked(lambda: socket.getaddrinfo("localhost", 80), "dns")

    def test_A4_gethostbyname(self):
        self.blocked(lambda: socket.gethostbyname("localhost"), "dns")

    def test_A5_gethostbyname_ex(self):
        self.blocked(lambda: socket.gethostbyname_ex("localhost"), "dns")

    def test_A6_subprocess_run(self):
        self.blocked(lambda: subprocess.run([sys.executable, "-c", "0"]), "spawn")

    def test_A7_subprocess_popen(self):
        self.blocked(lambda: subprocess.Popen([sys.executable, "-c", "0"]), "spawn")

    def test_A8_os_system(self):
        self.blocked(lambda: os.system('"%s" -c 0' % sys.executable), "spawn")

    def test_A9_restored_after_uninstall(self):
        self.g.uninstall()
        self.assertEqual(subprocess.run([sys.executable, "-c", "0"]).returncode, 0)
        self.assertTrue(socket.getaddrinfo("localhost", 80))


if __name__ == "__main__":
    unittest.main()
