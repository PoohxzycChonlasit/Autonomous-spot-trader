"""Soak piece 2: hash-chained heartbeat (60 s wall), pid, boot id, UTC + ICT, min equity + ts."""
import importlib, importlib.util, json, os, shutil, tempfile, unittest


def mod():
    return importlib.import_module("tools.soak_heartbeat") if importlib.util.find_spec("tools") and \
        importlib.util.find_spec("tools.soak_heartbeat") else None


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.m = mod(); self.assertIsNotNone(self.m, "tools.soak_heartbeat missing")
        self.p = os.path.join(self.d, "hb.jsonl")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def hb(self):
        return self.m.SoakHeartbeat(self.p, interval_s=60, pid=4242, boot_id="boot-a")

    def test_H1_interval_and_fields(self):
        h = self.hb(); w = 1790553600.0                       # 2026-09-28T00:00:00Z
        for k in range(0, 300, 1):
            h.maybe_write(w + k, {"replay_ts": 1, "min_equity": 99.5, "min_equity_ts": 7, "equity": 99.6})
        lines = [json.loads(x) for x in open(self.p)]
        self.assertEqual([x["seq"] for x in lines], [1, 2, 3, 4, 5])          # t=0,60,120,180,240
        x = lines[0]
        self.assertEqual((x["pid"], x["boot_id"]), (4242, "boot-a"))
        self.assertEqual(x["wall_ts_utc"], "2026-09-28T00:00:00Z"); self.assertEqual(x["wall_ts_ict"], "2026-09-28T07:00:00+07:00")
        self.assertEqual((x["min_equity"], x["min_equity_ts"]), (99.5, 7))

    def test_H2_chain(self):
        h = self.hb()
        for k in range(4):
            h.maybe_write(1790553600.0 + 60 * k, {"x": k})
        lines = open(self.p).read().splitlines()
        self.assertEqual(self.m.verify_chain(lines), (True, "ok"))
        bad = lines[:]; obj = json.loads(bad[2]); obj["x"] = 99; bad[2] = json.dumps(obj)
        self.assertFalse(self.m.verify_chain(bad)[0])
        first = json.loads(lines[0]); self.assertEqual(first["prev_sha256"], "0" * 64)
        self.assertEqual(json.loads(lines[1])["prev_sha256"], first["sha256"])

    def test_H3_resume_chain_across_reopen_is_same_file(self):
        h = self.hb(); h.maybe_write(1790553600.0, {}); h2 = self.hb(); h2.maybe_write(1790546460.0, {})
        lines = open(self.p).read().splitlines()
        self.assertEqual(self.m.verify_chain(lines), (True, "ok")); self.assertEqual(json.loads(lines[1])["seq"], 2)


if __name__ == "__main__":
    unittest.main()
