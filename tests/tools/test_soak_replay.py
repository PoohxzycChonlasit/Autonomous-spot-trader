"""Soak piece 1: tools/soak_replay.py runner. Fake wall/monotonic clocks (sleep advances them); tiny synthetic zip."""
import calendar, importlib, importlib.util, io, json, os, shutil, socket, tempfile, unittest, zipfile

WS = calendar.timegm((2026, 9, 27, 22, 0, 0))


def mod():
    return importlib.import_module("tools.soak_replay") if importlib.util.find_spec("tools.soak_replay") else None


def mkzip(path, start, n, last_open=None):
    rows = []
    for i in range(n):
        o = (start + 900 * i) if last_open is None or i < n - 1 else last_open
        rows.append("%d,2000,2001,1999,2000,10,%d,0,0,0,0,0" % (o * 1000000, (o + 899) * 1000000 + 999999))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ETHUSDT-15m-2026-09.csv", "\n".join(rows) + "\n")


class Fake:
    def __init__(self):
        self.w, self.m = 1790560000.0, 5000.0

    def sleep(self, s):
        self.w += s; self.m += s


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.m = mod(); self.assertIsNotNone(self.m, "tools.soak_replay missing")
        self.zip = os.path.join(self.d, "bars.zip"); mkzip(self.zip, WS - 3600, 12)
        self.out = os.path.join(self.d, "run"); self.lock = os.path.join(self.d, "heavy.lock"); self.f = Fake()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_(self, extra=(), tty=False, zipf=None):
        argv = ["--state", self.out, "--window-start", "2026-09-27T22:00:00Z", "--hours", "0.5",
                "--bars", zipf or self.zip, "--lock", self.lock] + list(extra)
        return self.m.main(argv, wall=lambda: self.f.w, mono=lambda: self.f.m, sleep=self.f.sleep,
                           isatty=lambda fd: tty, boot_id=lambda: "boot-x")

    def start(self):
        return json.load(open(os.path.join(self.out, "START.json")))

    def test_R1_refuses_without_confirm_flag(self):
        self.assertEqual(self.run_(), 2); self.assertFalse(os.path.exists(os.path.join(self.out, "START.json")))

    def test_R2_refuses_if_lock_exists(self):
        open(self.lock, "w").close()
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 2)
        self.assertFalse(os.path.exists(os.path.join(self.out, "START.json")))

    def test_R3_refuses_with_tty(self):
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"], tty=True), 2)

    def test_R4_refuses_2026_10_data(self):
        z = os.path.join(self.d, "b2.zip"); mkzip(z, WS - 3600, 12, last_open=calendar.timegm((2026, 10, 1, 0, 0, 0)))
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"], zipf=z), 2)

    def test_R5_start_record(self):
        self.assertEqual(self.run_(["--confirm-no-heavy-jobs"]), 0)
        s = self.start()
        plan = os.path.join(self.m.REPO, "docs", "SOAK_PLAN_REPLAY_24h.md")
        import hashlib
        self.assertEqual(s["plan_sha256"], hashlib.sha256(open(plan, "rb").read()).hexdigest())
        for k in ("pid", "boot_id", "isatty", "git_head", "manifest", "wall_start_utc", "wall_start_ict", "argv"):
            self.assertIn(k, s)
        self.assertEqual(s["isatty"], {"stdin": False, "stdout": False, "stderr": False})
        self.assertEqual(s["mode"], "REPLAY"); self.assertEqual(s["signal_status"], "UNVALIDATED_SIGNAL")
        self.assertIn("paperbot/runtime/runtime.py", s["manifest"])
        from paperbot.runtime.journal import ChainJournal
        j = ChainJournal(os.path.join(self.out, "state", "journal.sqlite"))
        st = [p for _, _, p in j.events("START")]
        self.assertEqual(len(st), 1); self.assertEqual(st[0]["run_meta"]["plan_sha256"], s["plan_sha256"])
        self.assertTrue(st[0]["soak"])

    def test_R6_pacing_1x(self):
        self.run_(["--confirm-no-heavy-jobs"])
        e = json.load(open(os.path.join(self.out, "END.json")))
        self.assertAlmostEqual(e["wall_elapsed_s"], 1800, delta=2)          # 0.5 h replay == 0.5 h wall
        self.assertEqual(e["bars_delivered"], 2)                            # 22:00, 22:15 (closes <= 22:30)
        self.assertEqual(e["end_reason"], "window_end")

    def test_R7_socket_guard_zero_network(self):
        g = self.m.SocketGuard(); g.install()
        try:
            with self.assertRaises(OSError):
                socket.create_connection(("127.0.0.1", 9))
            self.assertEqual(g.attempts, 1)
        finally:
            g.uninstall()
        self.run_(["--confirm-no-heavy-jobs"])
        self.assertEqual(json.load(open(os.path.join(self.out, "END.json")))["network_attempts"], 0)

    def test_R8_only_runner_reads_wall_clock(self):
        import re
        root = self.m.REPO; hits = []
        for base in ("paperbot/runtime",):
            for fn in os.listdir(os.path.join(root, base)):
                if fn.endswith(".py") and re.search(r"time\.time\(|datetime\.now|time\.monotonic", open(os.path.join(root, base, fn)).read()):
                    hits.append(fn)
        self.assertEqual(hits, [])

    def test_R9_heartbeat_every_60s(self):
        self.run_(["--confirm-no-heavy-jobs"])
        from tools.soak_heartbeat import verify_chain
        lines = open(os.path.join(self.out, "soak_heartbeat.jsonl")).read().splitlines()
        self.assertEqual(verify_chain(lines), (True, "ok"))
        ts = [json.loads(x)["wall_t"] for x in lines]
        self.assertLessEqual(max(b - a for a, b in zip(ts, ts[1:])), 61); self.assertGreaterEqual(len(ts), 30)
        self.assertIn("min_equity", json.loads(lines[-1]))


if __name__ == "__main__":
    unittest.main()
