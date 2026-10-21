"""Vertical slice engine: bar -> validate -> signal -> risk -> v4 intent lock -> sim fill -> r3 ledger
-> SQLite log. Restart-safe. Clock injected; this module never reads the wall clock.
Timing: a signal computed on bar t's close executes at bar t+1's open (never earlier)."""
import os
from decimal import Decimal as D
from .config import require_sim_mode
from .core import lifecycle_v4 as L4
from .core import virtual_ledger_r3 as R3
from .data import Bar
from .journal import Journal
from .risk import verify_risk_config, approve
from .sim_broker import SimExchange, fill_price, stop_plus_slippage_floor
from .validate import DataError, check_bar, check_sequence, check_fresh


class Engine:
    def __init__(self, mode, db_path, state_dir, clock, signal=None, symbol="BTCUSDT", interval=60,
                 risk_limits=None, approvals_db=None, exchange=None):
        self.mode = require_sim_mode(mode)
        self.risk_digest = verify_risk_config(risk_limits)        # fail closed before anything else
        if clock is None:
            raise ValueError("an injected clock is required")
        self.clock, self.symbol, self.interval, self.signal = clock, symbol, interval, signal
        os.makedirs(state_dir, exist_ok=True)
        self.db = Journal(db_path)
        self.ex = exchange if exchange is not None else SimExchange()
        self.om = L4.OrderManager(self.ex, os.path.join(state_dir, "orders.json"), approvals_db=approvals_db,
                                  task_id="M-PAPER-001")
        self.ledger = R3.VirtualLedger(os.path.join(state_dir, "ledger.json"))
        self.index = self.db.get_meta("index", 0)
        lb = self.db.get_meta("last_bar")
        self.last_bar = Bar(int(lb[0]), *[D(x) for x in lb[1:]]) if lb else None
        self.pending = self.db.get_meta("pending")
        self.entry_index = self.db.get_meta("entry_index")
        self.history = []
        self._recover()

    # ---------- state ----------
    @property
    def halted(self):
        return bool(self.om.halted or self.ledger.halted)

    def _save(self):
        lb = list(self.last_bar) if self.last_bar else None
        self.db.set_meta(index=self.index, last_bar=[str(x) for x in lb] if lb else None,
                         pending=self.pending, entry_index=self.entry_index)

    def _d(self, kind, bar=None, detail=None, index=None):
        self.db.decision(self.clock.now(), bar.ts if bar else None, self.index if index is None else index, kind, detail)

    def _halt(self, reason, bar=None):
        if not self.om.halted:
            self.om._halt(reason)          # v4 persisted halt; cleared only with a Risk approval
        self.db.halt(self.clock.now(), reason)
        self._d("HALT", bar, {"reason": reason})

    def _recover(self):
        notes = {}
        for cid, r in list(self.om.j.items()):
            if r["state"] in self.om.TERMINAL | self.om.HOLD | {"INTENT"}:
                continue
            try:
                self.om.reconcile(cid)
            except L4.ExchangeError as e:
                notes[cid] = "unresolved %s" % e.code
            notes[cid] = self.om.j[cid]["state"]
        self.ledger.reconcile(self.om.j)
        blocked = [i for (i, s) in self.db.q("SELECT intent_id, state FROM intents")
                   if s not in ("FILLED", "REJECTED", "CANCELED", "NOT_SENT")]
        if notes or blocked or self.halted:
            self._d("RECOVERY", self.last_bar, {"orders": notes, "unresolved_intents": blocked,
                                                "halted": self.halted})
        if any(s not in self.om.TERMINAL for s in notes.values()) and not self.halted:
            self._halt("RECOVERY_UNRESOLVED_ORDER")

    def clear_halt(self, approval_id):
        """Only with a matching, unused Risk approval (lifecycle v3/v4 provenance check)."""
        if self.ledger.halted:
            raise PermissionError("ledger RISK_BREACH halt is not clearable in M-PAPER-001")
        self.om.clear_halt(approval_id)          # raises PermissionError when not authorised
        self.db.clear_halts(self.clock.now())
        self._d("HALT_CLEARED", None, {"approval_id": approval_id})

    # ---------- orders ----------
    def submit(self, intent_id, side, qty, price, signal_index, parts=None, bar=None):
        """Returns list of fills. Journal dedupe on intent_id: a re-sent intent never reaches the venue."""
        if self.halted:
            self._d("REFUSED_HALTED", bar, {"intent_id": intent_id})
            return []
        if self.db.has_intent(intent_id):
            self._d("DEDUPE_NO_SEND", bar, {"intent_id": intent_id})
            return []
        cid = L4.client_order_id(intent_id, self.symbol, side, qty, price)
        self.db.add_intent(intent_id, cid, self.clock.now(), signal_index, self.index, side, qty, price)
        try:
            cid, r = self.om.place(intent_id, self.symbol, side, qty, price)
        except L4.IntentBlocked as e:
            self.db.set_intent_state(intent_id, "BLOCKED")
            self._d("INTENT_BLOCKED", bar, {"intent_id": intent_id, "error": str(e)})
            return []
        fills = []
        if r["state"] in ("NEW", "PARTIALLY_FILLED"):
            for part in parts or [qty]:
                self.ex.fill(cid, D(str(part)))
                self.om.reconcile(cid)
                self.ledger.reconcile(self.om.j)
                self.db.fill(self.clock.now(), intent_id, self.index, side, part, price)
                fills.append((D(str(part)), D(str(price))))
                if self.ledger.halted:
                    self._halt(self.ledger.halt_reason, bar)
                    break
        self.db.set_intent_state(intent_id, self.om.j[cid]["state"])
        self._d("TRADE" if fills else "ORDER_" + self.om.j[cid]["state"], bar,
                {"intent_id": intent_id, "side": side, "qty": str(qty), "price": str(price),
                 "fills": [[str(a), str(b)] for a, b in fills]})
        return fills

    def _enter(self, bar):
        px = fill_price("BUY", bar.open)
        try:
            ap = approve(self.ledger, self.symbol, px)
        except (R3.RiskReject, R3.LedgerHalted) as e:
            self._d("RISK_REJECT", bar, {"error": str(e)})
            return
        iid = "ENTER-%d" % self.pending["signal_index"]
        cid = L4.client_order_id(iid, self.symbol, "BUY", ap["qty"], px)
        if not self.db.has_intent(iid) and not self.halted:
            self.ledger.register(ap, cid)
        if self.submit(iid, "BUY", ap["qty"], px, self.pending["signal_index"], bar=bar):
            self.entry_index = self.index
        elif self.symbol in self.ledger.positions and D(self.ledger.positions[self.symbol]["qty"]) == 0:
            del self.ledger.positions[self.symbol]; self.ledger._save()

    def exit(self, ref, reason, signal_index, bar=None, parts=None):
        p = self.ledger.positions.get(self.symbol)
        if not p or D(p["qty"]) == 0:
            return []
        px, stop = fill_price("SELL", ref), D(p["stop"])
        fills = self.submit("EXIT-%s-%d" % (reason, signal_index), "SELL", D(p["qty"]), px, signal_index,
                            parts=parts, bar=bar)
        floor = stop_plus_slippage_floor(stop)
        for q, f in fills:
            if f < floor:
                d = {"fill": str(f), "stop": str(stop), "floor": str(floor), "qty": str(q), "reason": reason}
                self.db.anomaly(self.clock.now(), self.index, "SELL_WORSE_THAN_STOP_PLUS_SLIPPAGE", d)
                self._d("ANOMALY", bar, d)
        if self.symbol not in self.ledger.positions:
            self.entry_index = None
        return fills

    # ---------- bar loop ----------
    def on_bar(self, bar):
        if self.halted:
            self._d("HALTED_SKIP", bar)
            return False
        try:
            check_bar(bar)
            if self.last_bar is not None:
                check_sequence(self.last_bar, bar, self.interval)
            check_fresh(bar, self.clock.now(), self.interval)
        except DataError as e:
            self._halt("DATA_" + e.kind, bar)
            self._save()
            return False
        # 1) execute what earlier bars decided, at this bar's open
        if self.pending:
            act, self.pending = self.pending, None
            if act["action"] == "ENTER":
                self.pending = act
                self._enter(bar)
                self.pending = None
            elif act["action"] == "EXIT":
                self.exit(bar.open, "SIGNAL", act["signal_index"], bar)
        # 2) stop check within this bar
        p = self.ledger.positions.get(self.symbol)
        if p and not self.halted and bar.low <= D(p["stop"]):
            self.exit(min(bar.open, D(p["stop"])), "STOP", self.index, bar)
        # 3) decide on this bar's close (history up to and including this bar only)
        self.history.append(bar)
        if not self.halted:
            if self.signal is None:
                self._d("NO_TRADE", bar, {"why": "strategy trading disabled"})
            else:
                held = None if self.symbol not in self.ledger.positions else self.index - (self.entry_index or self.index)
                a = self.signal.decide(self.index, self.history, held)
                if a in ("ENTER", "EXIT"):
                    self.pending = {"action": a, "signal_index": self.index}
                    self._d("SIGNAL_" + a, bar, {"label": self.signal.label})
                else:
                    self._d("NO_TRADE" if a == "NONE" else "HOLD", bar, {"label": self.signal.label})
        self.db.perf(bar.ts, self.clock.now(), self.index, self.ledger.mark({self.symbol: bar.close}))
        self.last_bar = bar
        self.index += 1
        self._save()
        return True

    def close(self):
        self.db.close()


def run_replay(engine, bars, clock):
    """Unattended REPLAY: the clock is set to each bar's close before the bar is processed."""
    for b in bars:
        clock.set(b.ts + engine.interval)
        engine.on_bar(b)
    return engine
