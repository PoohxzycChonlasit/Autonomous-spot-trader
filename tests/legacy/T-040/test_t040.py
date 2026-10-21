import os, sqlite3, tempfile, time, unittest, socket
from decimal import Decimal as D
from lifecycle_v3 import MockExchange, OrderManager

def _no_net(*a, **k): raise AssertionError("network call attempted")
socket.socket = _no_net; socket.create_connection = _no_net

def risk_write(db, task, role, halt_id, reason, scope="clear_halt", ts=None):
    """Simulates the Risk Officer's own writer (separate rw connection on a TEST db, never state.db)."""
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE IF NOT EXISTS risk_approvals(id INTEGER PRIMARY KEY, task_id, role, ts REAL, halt_id, halt_reason, scope)")
    cur = con.execute("INSERT INTO risk_approvals(task_id, role, ts, halt_id, halt_reason, scope) VALUES(?,?,?,?,?,?)",
                      (task, role, ts if ts is not None else time.time(), halt_id, reason, scope))
    con.commit(); i = cur.lastrowid; con.close(); return i

class T040(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.jp = os.path.join(self.d, "j.json"); self.db = os.path.join(self.d, "approvals_test.db")
        risk_write(self.db, "init", "none", None, None, "init")  # create table
        self.ex = MockExchange({"USDT": D("100"), "BTC": D("0.5")})
        self.om = self._om()
    def _om(self): return OrderManager(self.ex, self.jp, approvals_db=self.db, task_id="T-013")
    def _halt(self):
        self.ex.balances["BTC"] += D("0.00001"); self.assertTrue(self.om.balance_check(opening_btc=D("0.5"))["halted"])
    def _new(self, om, cid):
        om.intent(cid, "BTCUSDT", "BUY", D("1"), D("10")); return om.submit(cid)
    def test_1_unauthorized_clear_denied(self):
        self._halt()
        for bad in ("Risk Officer", None, 999):
            with self.assertRaises(PermissionError): self.om.clear_halt(bad)
        self.assertTrue(self.om.halted)
    def test_2_forged_role_or_mismatch_denied(self):
        self._halt(); h, r = self.om.halt_id, self.om.halt_reason
        cases = [("T-013", "Execution Trader", h, r, "clear_halt"), ("T-999", "Risk Officer", h, r, "clear_halt"),
                 ("T-013", "Risk Officer", "otherhalt", r, "clear_halt"), ("T-013", "Risk Officer", h, "SOME OTHER REASON", "clear_halt"),
                 ("T-013", "Risk Officer", h, r, "resolve_hold")]
        for c in cases:
            with self.assertRaises(PermissionError): self.om.clear_halt(risk_write(self.db, *c))
        with self.assertRaises(PermissionError): self.om.clear_halt(risk_write(self.db, "T-013", "Risk Officer", h, r, ts=self.om.halted_at - 10))
        self.assertTrue(self.om.halted)
    def test_3_old_approval_reuse_denied(self):
        self._halt(); a = risk_write(self.db, "T-013", "Risk Officer", self.om.halt_id, self.om.halt_reason)
        self.om.clear_halt(a); self.assertFalse(self.om.halted)
        self._halt()
        with self.assertRaises(PermissionError): self.om.clear_halt(a)          # reuse on new halt
        self.assertTrue(self.om.halted)
    def test_4_restart_while_halted_stays_halted(self):
        self._halt(); hid = self.om.halt_id; calls = self.ex.new_order_calls
        om2 = self._om()
        self.assertTrue(om2.halted); self.assertEqual(om2.halt_id, hid); self.assertIn("BALANCE_MISMATCH", om2.halt_reason)
        self.assertEqual(om2.escalations[-1]["to"], "Risk")
        with self.assertRaises(RuntimeError): self._new(om2, "x")
        self.assertEqual(self.ex.new_order_calls, calls)
    def test_5_valid_clear_after_restart_resumes_safely(self):
        self._halt(); a = risk_write(self.db, "T-013", "Risk Officer", self.om.halt_id, self.om.halt_reason)
        om2 = self._om(); om2.clear_halt(a); self.assertFalse(om2.halted)
        om3 = self._om(); self.assertFalse(om3.halted); self.assertIn(a, om3.consumed_approvals)   # consumption persisted
        self.ex.balances["BTC"] -= D("0.00001")
        self.assertEqual(self._new(om3, "c1")["state"], "NEW"); self.assertEqual(self.ex.new_order_calls, 1)
    def test_6_execution_cannot_write_approvals(self):
        con = sqlite3.connect("file:%s?mode=ro" % self.db, uri=True)
        with self.assertRaises(sqlite3.OperationalError):
            con.execute("INSERT INTO risk_approvals(task_id, role) VALUES('T-013','Risk Officer')")
        con.close()
        import inspect, lifecycle_v3
        src = inspect.getsource(lifecycle_v3)
        self.assertNotIn("INSERT", src); self.assertNotIn("UPDATE risk", src); self.assertIn("mode=ro", src)
    def test_7_hold_resolution_needs_matching_approval_once(self):
        self.ex.fail_next = "timeout"; self._new(self.om, "c1"); r = self.om.reconcile("c1")
        self.assertEqual(r["state"], "UNKNOWN_HOLD")
        with self.assertRaises(PermissionError): self.om.risk_resolve_hold("c1", "Risk Officer")
        om2 = self._om(); self.assertEqual(om2.j["c1"]["state"], "UNKNOWN_HOLD"); self.assertEqual(om2.escalations[-1]["to"], "Risk")
        a = risk_write(self.db, "T-013", "Risk Officer", om2.j["c1"]["hold_id"], "UNKNOWN_HOLD", "resolve_hold")
        self.assertEqual(om2.risk_resolve_hold("c1", a)["state"], "NOT_PLACED")
        om2.submit("c1"); self.assertEqual(self.ex.new_order_calls, 1)
    def test_8_socket_blocked(self):
        with self.assertRaises(AssertionError): socket.create_connection(("example.com", 80))
if __name__ == "__main__": unittest.main(verbosity=2)
