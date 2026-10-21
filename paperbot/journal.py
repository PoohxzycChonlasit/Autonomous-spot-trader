"""SQLite decision/performance log. journal_mode=DELETE (not WAL) so a closed DB file is byte-
deterministic for the replay-hash test. Every timestamp comes from the injected clock."""
import json, sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions(seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL, bar_ts INTEGER,
    bar_index INTEGER, kind TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS intents(intent_id TEXT PRIMARY KEY, cid TEXT NOT NULL, ts INTEGER NOT NULL,
    signal_index INTEGER, exec_index INTEGER, side TEXT, qty TEXT, price TEXT, state TEXT);
CREATE TABLE IF NOT EXISTS fills(seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL, intent_id TEXT, bar_index INTEGER,
    side TEXT, qty TEXT, price TEXT);
CREATE TABLE IF NOT EXISTS halts(seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL, reason TEXT, cleared_ts INTEGER);
CREATE TABLE IF NOT EXISTS anomalies(seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL, bar_index INTEGER, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS perf(bar_ts INTEGER PRIMARY KEY, ts INTEGER NOT NULL, bar_index INTEGER, cash TEXT,
    equity TEXT, realized TEXT, fees TEXT);
"""


class Journal:
    def __init__(self, path):
        self.con = sqlite3.connect(path, isolation_level=None)
        self.con.execute("PRAGMA journal_mode=DELETE")
        self.con.execute("PRAGMA synchronous=FULL")
        self.con.executescript(SCHEMA)

    def _w(self, sql, args=()):
        with self.con:
            self.con.execute("BEGIN")
            return self.con.execute(sql, args)

    def q(self, sql, args=()):
        return self.con.execute(sql, args).fetchall()

    def decision(self, ts, bar_ts, bar_index, kind, detail=None):
        self._w("INSERT INTO decisions(ts,bar_ts,bar_index,kind,detail) VALUES(?,?,?,?,?)",
                (ts, bar_ts, bar_index, kind, json.dumps(detail, sort_keys=True, default=str) if detail is not None else None))

    def has_intent(self, intent_id):
        return bool(self.q("SELECT 1 FROM intents WHERE intent_id=?", (intent_id,)))

    def add_intent(self, intent_id, cid, ts, signal_index, exec_index, side, qty, price):
        self._w("INSERT INTO intents VALUES(?,?,?,?,?,?,?,?,?)",
                (intent_id, cid, ts, signal_index, exec_index, side, str(qty), str(price), "INTENT"))

    def set_intent_state(self, intent_id, state):
        self._w("UPDATE intents SET state=? WHERE intent_id=?", (state, intent_id))

    def fill(self, ts, intent_id, bar_index, side, qty, price):
        self._w("INSERT INTO fills(ts,intent_id,bar_index,side,qty,price) VALUES(?,?,?,?,?,?)",
                (ts, intent_id, bar_index, side, str(qty), str(price)))

    def halt(self, ts, reason):
        self._w("INSERT INTO halts(ts,reason) VALUES(?,?)", (ts, reason))

    def clear_halts(self, ts):
        self._w("UPDATE halts SET cleared_ts=? WHERE cleared_ts IS NULL", (ts,))

    def anomaly(self, ts, bar_index, kind, detail):
        self._w("INSERT INTO anomalies(ts,bar_index,kind,detail) VALUES(?,?,?,?)",
                (ts, bar_index, kind, json.dumps(detail, sort_keys=True, default=str)))

    def perf(self, bar_ts, ts, bar_index, m):
        self._w("INSERT OR REPLACE INTO perf VALUES(?,?,?,?,?,?,?)",
                (bar_ts, ts, bar_index, str(m["cash"]), str(m["equity"]), str(m["realized"]), str(m["fees"])))

    def get_meta(self, k, default=None):
        r = self.q("SELECT v FROM meta WHERE k=?", (k,))
        return json.loads(r[0][0]) if r else default

    def set_meta(self, **kv):
        with self.con:
            self.con.execute("BEGIN")
            for k, v in sorted(kv.items()):
                self.con.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v, sort_keys=True, default=str)))

    def close(self):
        self.con.close()
