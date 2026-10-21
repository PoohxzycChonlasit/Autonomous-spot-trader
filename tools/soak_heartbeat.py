"""Soak heartbeat: JSONL, one line per interval_s of WALL time (caller passes wall seconds), hash-chained:
sha256 = sha256(prev_sha256 || canonical(line without sha256)); first prev_sha256 = 64 zeros. fsync per line."""
import hashlib, json, os

GENESIS = "0" * 64


def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def iso(ts, offset_h=0):
    from paperbot.runtime.journal import iso_utc
    s = iso_utc(int(ts) + offset_h * 3600)
    return s if offset_h == 0 else s.replace("Z", "+%02d:00" % offset_h)


def line_sha(obj):
    body = {k: v for k, v in obj.items() if k != "sha256"}
    return hashlib.sha256((body["prev_sha256"] + canonical(body)).encode()).hexdigest()


def verify_chain(lines):
    prev, want = GENESIS, 1
    for n, raw in enumerate(lines, 1):
        try:
            o = json.loads(raw)
        except ValueError:
            return False, "line %d not json" % n
        if o.get("seq") != want:
            return False, "seq %r != %d at line %d" % (o.get("seq"), want, n)
        if o.get("prev_sha256") != prev or o.get("sha256") != line_sha(o):
            return False, "sha chain broken at line %d" % n
        prev, want = o["sha256"], want + 1
    return True, "ok"


class SoakHeartbeat:
    def __init__(self, path, interval_s, pid, boot_id):
        self.path, self.interval, self.pid, self.boot_id = path, float(interval_s), pid, boot_id
        self.seq, self.prev, self.last = 0, GENESIS, None
        if os.path.exists(path):
            lines = [l for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
            if lines:
                o = json.loads(lines[-1]); self.seq, self.prev = o["seq"], o["sha256"]

    def maybe_write(self, wall_s, fields):
        if self.last is not None and wall_s - self.last < self.interval:
            return None
        self.last = wall_s; self.seq += 1
        o = dict(fields, seq=self.seq, wall_t=wall_s, wall_ts_utc=iso(wall_s), wall_ts_ict=iso(wall_s, 7),
                 pid=self.pid, boot_id=self.boot_id, prev_sha256=self.prev)
        o["sha256"] = line_sha(o)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(canonical(o) + "\n"); f.flush(); os.fsync(f.fileno())
        self.prev = o["sha256"]
        return o
