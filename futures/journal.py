"""SQLite journal: persistent halts, client order ids, state snapshot, report events."""
import json, sqlite3


class Journal:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS halts(id INTEGER PRIMARY KEY, ts REAL, reason TEXT);"
            "CREATE TABLE IF NOT EXISTS cids(cid TEXT PRIMARY KEY, ts REAL);"
            "CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);"
            "CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, amount REAL);")
        self.db.commit()

    def halt(self, ts, reason):
        self.db.execute("INSERT INTO halts(ts, reason) VALUES(?,?)", (ts, reason)); self.db.commit()

    def halts(self):
        return [r[0] for r in self.db.execute("SELECT reason FROM halts ORDER BY id")]

    def claim_cid(self, cid, ts):
        try:
            self.db.execute("INSERT INTO cids VALUES(?,?)", (cid, ts)); self.db.commit(); return True
        except sqlite3.IntegrityError:
            return False

    def has_cid(self, cid):
        return self.db.execute("SELECT 1 FROM cids WHERE cid=?", (cid,)).fetchone() is not None

    def save(self, state):
        self.db.execute("INSERT OR REPLACE INTO kv VALUES('state',?)", (json.dumps(state),)); self.db.commit()

    def load(self):
        r = self.db.execute("SELECT v FROM kv WHERE k='state'").fetchone()
        return json.loads(r[0]) if r else None

    def event(self, ts, kind, amount):
        self.db.execute("INSERT INTO events(ts, kind, amount) VALUES(?,?,?)", (ts, kind, amount)); self.db.commit()

    def events(self, t0, t1):
        return list(self.db.execute("SELECT ts, kind, amount FROM events WHERE ts>=? AND ts<? ORDER BY id", (t0, t1)))
