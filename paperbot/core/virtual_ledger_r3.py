"""T-043 virtual_ledger_r3 (incident LEDGER_PARTIAL_FILL_LOSS, round 1/2): copy of T-041 r2 + fix: the 0.50 max loss
is checked on the CUMULATIVE realized PnL of a position (all exit fills, keyed by entry_cid, incl. entry+exit fees), not per fill.
All bounds unchanged.
T-041 repair round 2 (PRE_T013_CONDITIONS 2/2): Risk binding bounds. Hard cap 27.00 (constant), sizing with
ASSUMED stressed fees 0.60% RT + ASSUMED slippage 0.2%. Fill fees still 0.30% default / 0.60% stressed.
T-041 isolated virtual $100 ledger (record of truth; NOT the testnet balance). Mock only, no network.
State lives in its own JSON file (caller passes a temp path). All money in Decimal."""
import json, os, time
from decimal import Decimal as D, ROUND_DOWN

STEP = {"BTCUSDT": D("0.00001"), "ETHUSDT": D("0.0001")}
EXCHANGE_MIN_NOTIONAL = D("5")
MIN_NOTIONAL_BAR = D("20")
MAX_NOTIONAL_CAP = D("27.00")          # hard Risk cap, constant (not formula-derived)
MAX_RISK_PER_TRADE = D("0.50")
AGG_RISK_CAP = D("0.66")
MIN_STOP_PCT = D("0.01")
MAX_STOP_PCT = D("0.017")
FEES_RT_DEFAULT = D("0.0030")
FEES_RT_STRESSED = D("0.0060")
SIZING_FEES_RT = D("0.0060")           # ASSUMED: sizing always uses stressed fees
SIZING_SLIPPAGE = D("0.002")           # ASSUMED slippage 0.2%
SLIPPAGE = SIZING_SLIPPAGE
MAX_OPEN_POSITIONS = 1

class RiskReject(Exception): pass
class LedgerHalted(RuntimeError): pass

def round_down(qty, step): return (D(qty) / step).to_integral_value(rounding=ROUND_DOWN) * step

class VirtualLedger:
    def __init__(self, path, starting_cash=D("100"), stressed_fees=False, slippage=SLIPPAGE):
        self.path = path
        self.fees_rt = FEES_RT_STRESSED if stressed_fees else FEES_RT_DEFAULT
        self.slip = D(slippage)
        if os.path.exists(path):
            with open(path) as f: s = json.load(f)
            self.cash = D(s["cash"]); self.fees_paid = D(s["fees_paid"]); self.realized = D(s["realized"])
            self.positions = s["positions"]; self.applied = {k: D(v) for k, v in s["applied"].items()}
            self.breaches = s["breaches"]; self.halted = s["halted"]; self.halt_reason = s["halt_reason"]
            self.trades = s["trades"]; self.position_pnl = s.get("position_pnl", {})
        else:
            self.cash = D(starting_cash); self.fees_paid = D("0"); self.realized = D("0")
            self.positions = {}; self.applied = {}; self.breaches = []; self.halted = False; self.halt_reason = None
            self.trades = []; self.position_pnl = {}; self._save()
    def _save(self):
        s = {"cash": str(self.cash), "fees_paid": str(self.fees_paid), "realized": str(self.realized),
             "positions": self.positions, "applied": {k: str(v) for k, v in self.applied.items()},
             "breaches": self.breaches, "halted": self.halted, "halt_reason": self.halt_reason, "trades": self.trades, "position_pnl": self.position_pnl}
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f: json.dump(s, f, default=str)
        os.replace(tmp, self.path)
    # ---- risk ----
    def risk_frac(self, stop_pct): return D(stop_pct) + SIZING_FEES_RT + SIZING_SLIPPAGE   # ASSUMED stressed sizing
    def max_notional(self, stop_pct): return min(MAX_NOTIONAL_CAP, (MAX_RISK_PER_TRADE / self.risk_frac(stop_pct)).quantize(D("0.01"), rounding=ROUND_DOWN))
    def open_risk(self): return sum((D(p["risk"]) for p in self.positions.values()), D("0"))
    def pretrade(self, symbol, entry, stop, notional):
        """Returns an approved {qty, notional, risk}. Raises RiskReject. qty rounded DOWN to step, never up."""
        if self.halted: raise LedgerHalted("ledger halted: %s" % self.halt_reason)
        entry, stop, notional = D(str(entry)), D(str(stop)), D(str(notional))
        if symbol not in STEP: raise RiskReject("unknown symbol step")
        if len(self.positions) >= MAX_OPEN_POSITIONS: raise RiskReject("max 1 open position")
        stop_pct = (entry - stop) / entry
        if stop_pct < MIN_STOP_PCT: raise RiskReject("stop < 1%%: %s" % stop_pct)
        if stop_pct > MAX_STOP_PCT: raise RiskReject("stop > 1.7%%: %s" % stop_pct)
        if notional > self.max_notional(stop_pct): raise RiskReject("requested notional %s > max %s" % (notional, self.max_notional(stop_pct)))
        qty = round_down(notional / entry, STEP[symbol])
        n = qty * entry
        if n < EXCHANGE_MIN_NOTIONAL: raise RiskReject("below exchange minNotional 5")
        if n < MIN_NOTIONAL_BAR: raise RiskReject("notional %s < min_notional_bar 20" % n)
        if n > self.max_notional(stop_pct): raise RiskReject("notional %s > max %s" % (n, self.max_notional(stop_pct)))
        risk = n * self.risk_frac(stop_pct)
        if risk > MAX_RISK_PER_TRADE: raise RiskReject("risk %s > 0.50" % risk)
        if self.open_risk() + risk > AGG_RISK_CAP: raise RiskReject("aggregate risk > 0.66")
        if n * (1 + self.fees_rt / 2) > self.cash: raise RiskReject("insufficient virtual cash")
        return {"symbol": symbol, "qty": qty, "notional": n, "entry": entry, "stop": stop, "stop_pct": stop_pct, "risk": risk}
    def register(self, approved, client_id):
        """Bind an approved entry to the lifecycle client id so fills can be reconciled."""
        self.positions[approved["symbol"]] = {"qty": "0", "avg": "0", "stop": str(approved["stop"]), "risk": str(approved["risk"]),
                                              "entry_cid": client_id, "cost": "0", "entry_fees": "0"}
        self._save()
    # ---- fills ----
    def apply_fill(self, client_id, symbol, side, qty, price):
        qty, price = D(str(qty)), D(str(price))
        if qty <= 0: return
        fee = qty * price * self.fees_rt / 2
        self.fees_paid += fee; self.cash -= fee
        if side == "BUY":
            p = self.positions.setdefault(symbol, {"qty": "0", "avg": "0", "stop": "0", "risk": "0", "entry_cid": client_id, "cost": "0", "entry_fees": "0"})
            q0, a0 = D(p["qty"]), D(p["avg"])
            p["avg"] = str((q0 * a0 + qty * price) / (q0 + qty)); p["qty"] = str(q0 + qty)
            p["entry_fees"] = str(D(p["entry_fees"]) + fee)
            self.cash -= qty * price
        else:
            p = self.positions[symbol]; q0, avg = D(p["qty"]), D(p["avg"])
            if qty > q0: raise ValueError("sell exceeds position")
            ef = D(p["entry_fees"]) * qty / q0
            pnl = (price - avg) * qty - fee - ef
            self.realized += pnl; self.cash += qty * price
            p["entry_fees"] = str(D(p["entry_fees"]) - ef); p["qty"] = str(q0 - qty)
            key = p.get("entry_cid") or symbol          # cumulative per position, keyed by entry_cid
            cum = D(self.position_pnl.get(key, "0")) + pnl
            self.position_pnl[key] = str(cum)
            self.trades.append({"symbol": symbol, "entry_cid": key, "qty": str(qty), "entry": str(avg), "exit": str(price),
                                "pnl": str(pnl), "cum_pnl": str(cum)})
            if cum < -MAX_RISK_PER_TRADE and not any(b.get("entry_cid") == key for b in self.breaches):
                self.breaches.append({"ts": time.time(), "symbol": symbol, "entry_cid": key, "fill_pnl": str(pnl),
                                      "cum_pnl": str(cum), "reason": "CUMULATIVE_LOSS_BEYOND_0.50"})
                self.halted = True; self.halt_reason = "RISK_BREACH cumulative loss %s > 0.50 (position %s)" % (cum, key)
            if D(p["qty"]) == 0: del self.positions[symbol]
        self._save()
    def reconcile(self, journal):
        """Apply only the executedQty deltas not yet applied (idempotent) from lifecycle journal records."""
        n = 0
        for cid, r in journal.items():
            ex = D(r.get("executedQty", "0")); done = self.applied.get(cid, D("0"))
            if ex > done:
                self.applied[cid] = ex; self.apply_fill(cid, r["symbol"], r["side"], ex - done, r["price"]); n += 1
        self._save(); return n
    def mark(self, prices):
        unreal = sum(((D(str(prices[s])) - D(p["avg"])) * D(p["qty"]) for s, p in self.positions.items()), D("0"))
        pos_val = sum((D(str(prices[s])) * D(p["qty"]) for s, p in self.positions.items()), D("0"))
        return {"cash": self.cash, "unrealized": unreal, "realized": self.realized, "fees": self.fees_paid, "equity": self.cash + pos_val}
