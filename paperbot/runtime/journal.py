"""G-07 hash-chained, append-only event journal (T-057 v3 sec 4.2).

Each row: seq (strictly +1 from 1), event_id (deterministic; duplicate = no-op), ts_utc, kind, payload,
prev_hash, hash = sha256(prev_hash || canonical_json({seq, event_id, ts_utc, kind, payload})).
State is ONLY ever changed by folding events (apply()), so replay(journal) == live state by construction;
a snapshot file (atomic tmp -> fsync -> rename -> fsync dir) is compared field-for-field on startup.
Seq gap, hash break or replay != snapshot -> caller HALTs; no auto-repair."""
import copy, hashlib, json, os, sqlite3

GENESIS = "0" * 64


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def iso_utc(ts):
    """Epoch seconds -> ISO 8601 Z without the wall clock (pure arithmetic, proleptic Gregorian)."""
    ts = int(ts); days, rem = divmod(ts, 86400)
    z = days + 719468; era = z // 146097; doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100); mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1; m = mp + 3 if mp < 10 else mp - 9; y = yoe + era * 400 + (m <= 2)
    return "%04d-%02d-%02dT%02d:%02d:%02dZ" % (y, m, d, rem // 3600, rem % 3600 // 60, rem % 60)


IS_WINDOWS = os.name == "nt"     # directories cannot be opened/fsynced on Windows; NTFS rename is metadata-journaled


def atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    if IS_WINDOWS:
        return
    fd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def empty_state():
    return {"wallet": 0.0, "start": None, "hwm": None, "position": None, "halts": {}, "cids": [],
            "intents": {}, "day_net": {}, "approvals_used": [], "blocked_days": [], "reports": [],
            "risk_mult": 1.0, "fills": 0, "anomalies": 0, "last_open_time": None,
            "day_fees": {}, "day_base_info": {}, "day_funding": {},
            "day_funding_modes": {}, "consecutive_losses": 0, "last_trade_net": None,
            "day_funding_vision": {}, "day_funding_shadow": {},
            "run_status": "OK", "stale_mark_trades": 0, "day_stale": {}, "day_stale_net": {},
            "min_equity": None, "min_equity_ts": None}


def apply(state, kind, p):
    """Pure fold. The only place state changes."""
    s = state
    if kind == "START":
        if s["start"] is None:
            s["start"] = s["wallet"] = s["hwm"] = s["min_equity"] = float(p["equity"])
    elif kind == "CID_CLAIM":
        s["cids"].append(p["cid"])
    elif kind == "INTENT":
        s["intents"][p["cid"]] = {"status": p["status"], "since": p.get("since"), "order": p.get("order")}
    elif kind == "FILL":
        day = str(p["day"]); fee = float(p["fee"])
        if p["leg"] == "open":
            s["position"] = {"cid": p["cid"], "side": p["side"], "qty": p["qty"], "entry": p["price"],
                             "stop": p["stop"], "notional": p["notional"], "ts": p["ts"], "stop_pct": p["stop_pct"],
                             "open_fee": fee, "funding": 0.0, "funding_modes": []}
            net = -fee
        else:
            net = float(p["gross"]) - fee; pos = s["position"] or {}
            tn = net - pos.get("open_fee", 0.0) + pos.get("funding", 0.0)
            s["last_trade_net"] = tn
            s["consecutive_losses"] = s["consecutive_losses"] + 1 if tn < 0 else 0
            s["position"] = None
        s["wallet"] += net; s["day_net"][day] = s["day_net"].get(day, 0.0) + net; s["fills"] += 1
        s["day_fees"][day] = s["day_fees"].get(day, 0.0) + fee
        s["day_base_info"][day] = s["day_base_info"].get(day, 0.0) + float(p.get("base_cost_info", 0.0))
    elif kind == "FUNDING":
        day = str(p["day"]); a = float(p["amount"])
        s["wallet"] += a; s["day_net"][day] = s["day_net"].get(day, 0.0) + a
        s["day_funding"][day] = s["day_funding"].get(day, 0.0) + a
        s["day_funding_modes"][day] = sorted(set(s["day_funding_modes"].get(day, [])) | {p["mode"]})
        s["day_funding_shadow"][day] = s["day_funding_shadow"].get(day, 0.0) + float(p.get("shadow_assumed_replay", a))
        if p["mode"] == "actual_vision":
            s["day_funding_vision"][day] = s["day_funding_vision"].get(day, 0.0) + a
        if s["position"] and s["position"]["cid"] == p["cid"]:
            s["position"]["funding"] += a
            s["position"]["funding_modes"] = sorted(set(s["position"]["funding_modes"]) | {p["mode"]})
    elif kind == "RUN_STATUS":
        if s["run_status"] != "HALTED":                                   # HALTED is terminal for the run
            s["run_status"] = p["status"]
        s["stale_mark_trades"] = int(p["stale_mark_trades"])
    elif kind == "TRADE_METRICS" and p.get("price_estimated"):
        d = str(p["day"]); s["day_stale"][d] = s["day_stale"].get(d, 0) + 1
        s["day_stale_net"][d] = s["day_stale_net"].get(d, 0.0) + float(p["trade_net"])
    elif kind == "MIN_EQUITY":
        s["min_equity"] = float(p["equity"]); s["min_equity_ts"] = p["ts"]
    elif kind == "HWM_UPDATE":
        s["hwm"] = float(p["hwm"])
    elif kind == "RISK_MULT":
        s["risk_mult"] = float(p["mult"])
    elif kind == "HALT":
        s["halts"][p["halt_id"]] = {"gate": p["gate"], "reason": p["reason"], "day": p.get("day"),
                                    "clearable": p.get("clearable", "approval"), "cleared": False}
    elif kind == "APPROVAL":
        s["halts"][p["halt_id"]]["cleared"] = True; s["approvals_used"].append(p["approval_id"])
        if p.get("restore_risk"):
            s["risk_mult"] = 1.0
    elif kind == "DATA_BLOCKED":
        s["blocked_days"].append(str(p["day"]))
    elif kind == "DAILY_REPORT":
        s["reports"].append(str(p["day"]))
    elif kind == "ANOMALY":
        s["anomalies"] += 1
    elif kind == "BAR":
        s["last_open_time"] = p["open_time"]
    return s


class ChainJournal:
    def __init__(self, path):
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS chain(seq INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL,"
                        " ts_utc TEXT, kind TEXT, payload TEXT, prev_hash TEXT, hash TEXT)")
        self.db.commit()
        self.snapshot_path = path + ".snapshot.json"

    @staticmethod
    def row_hash(prev, seq, event_id, ts_utc, kind, payload_json):
        return sha(prev + canonical({"seq": seq, "event_id": event_id, "ts_utc": ts_utc, "kind": kind,
                                     "payload": json.loads(payload_json)}))

    def tail(self):
        r = self.db.execute("SELECT seq, hash FROM chain ORDER BY seq DESC LIMIT 1").fetchone()
        return (r[0], r[1]) if r else (0, GENESIS)

    def has(self, event_id):
        return self.db.execute("SELECT 1 FROM chain WHERE event_id=?", (event_id,)).fetchone() is not None

    def append(self, ts, kind, payload, event_id=None):
        """Returns seq, or None when event_id already exists (idempotent no-op)."""
        pj = canonical(payload)
        event_id = event_id or sha(kind + "|" + pj)
        if self.has(event_id):
            return None
        seq, prev = self.tail(); seq += 1; ts_utc = iso_utc(ts)
        h = self.row_hash(prev, seq, event_id, ts_utc, kind, pj)
        self.db.execute("INSERT INTO chain VALUES(?,?,?,?,?,?,?)", (seq, event_id, ts_utc, kind, pj, prev, h))
        self.db.commit()
        return seq

    def rows(self):
        return list(self.db.execute("SELECT seq, event_id, ts_utc, kind, payload, prev_hash, hash FROM chain ORDER BY seq"))

    def verify(self):
        """(ok, reason). Checks seq contiguity and the full hash chain."""
        prev, want = GENESIS, 1
        for seq, eid, ts, kind, pj, ph, h in self.rows():
            if seq != want:
                return False, "seq_gap:%d!=%d" % (seq, want)
            if ph != prev or self.row_hash(prev, seq, eid, ts, kind, pj) != h:
                return False, "hash_break:%d" % seq
            prev, want = h, want + 1
        return True, "ok"

    def replay(self):
        st = empty_state()
        for _, _, _, kind, pj, _, _ in self.rows():
            apply(st, kind, json.loads(pj))
        return st

    def events(self, kind=None):
        return [(r[0], r[3], json.loads(r[4])) for r in self.rows() if kind is None or r[3] == kind]

    def write_snapshot(self, state):
        seq, h = self.tail()
        atomic_write(self.snapshot_path, canonical({"seq": seq, "hash": h, "state": state}))

    def read_snapshot(self):
        try:
            with open(self.snapshot_path, encoding="utf-8") as f:
                return json.load(f)
        except OSError:
            return None
        except ValueError:
            return {"corrupt": True}

    def check_snapshot(self, state):
        """replay state must equal the snapshot field-for-field (state normalised through JSON)."""
        snap = self.read_snapshot()
        if snap is None:
            return True, "no_snapshot"
        if snap.get("corrupt"):
            return False, "snapshot_corrupt"
        seq, h = self.tail()
        if snap.get("seq") != seq or snap.get("hash") != h:
            return False, "snapshot_seq_mismatch"
        if snap.get("state") != json.loads(canonical(copy.deepcopy(state))):
            return False, "replay_ne_snapshot"
        return True, "ok"
