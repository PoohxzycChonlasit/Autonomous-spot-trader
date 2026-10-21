"""Offline Binance-style USD-M perpetual simulator: isolated 1x, one position, LONG/SHORT.

Formulas: LONG pnl q*(exit-entry), SHORT q*(entry-exit); unrealized at MARK, realized at FILL.
Funding = q*mark*rate (rate>0: LONG pays, SHORT receives). Fee = taker * fill_qty * fill_price.
Liquidation = ESTIMATE, isolated one-way incl. liquidation fee (LF), maint amount 0:
  margin left at LP equals q*LP*(MMR+LF):  q*EP/L + side*q*(LP-EP) = q*LP*(MMR+LF)
  => LP = EP*(1 - side/L) / (1 - side*(MMR+LF));  1x: LONG LP = 0, SHORT LP = 2*EP/(1+MMR+LF).
MMR and LF are per-symbol fixture fields; every used field must have status VERIFIED to open. Day boundary UTC (epoch seconds // 86400).
"""
import hashlib, json, math
from decimal import Decimal
from .journal import Journal

EPS = 1e-12
SIDES = {"LONG": 1, "SHORT": -1}
KNOWN_STATES = {"NEW", "PARTIALLY_FILLED", "FILLED", "CANCELED", "EXPIRED", "REJECTED"}
REQUIRED_CFG = ("max_leverage", "max_loss_usd", "stress_rt_pct", "gap_allowance_pct", "funding_allowance_pct",
                "stale_after_s", "max_hold_s", "allowed_regime")
USED_FIELDS = ("min_notional", "step_size", "min_qty", "tick_size", "taker_fee", "liquidation_fee",
               "maintenance_margin_rate")


def _no(reason, **kw):
    return dict(ok=False, reason=reason, **kw)


class FuturesSim:
    def __init__(self, clock, journal_path, equity, config_path, fixture_path):
        self.clock, self.equity = clock, float(equity)
        self.j = Journal(journal_path)
        self.cfg = self._load_cfg(config_path)
        try:
            with open(fixture_path) as f:
                self.fix = json.load(f)
        except (OSError, ValueError):
            self.fix = None
        self.marks = {}
        st = self.j.load() or {}
        self.position = st.get("position")
        self.closed = st.get("closed", [])
        self.last_loss_notional = st.get("last_loss_notional")
        self.cum = st.get("cum", {"gross": 0.0, "fees": 0.0, "funding": 0.0})
        self.active_profile = st.get("profile", "default")

    # ---- config / halts
    def _load_cfg(self, path):
        try:
            raw = open(path, "rb").read()
            want = open(path + ".sha256").read().split()[0].strip().lower()
        except (OSError, IndexError):
            self._halt("config_missing"); return None
        if hashlib.sha256(raw).hexdigest() != want:
            self._halt("config_checksum_mismatch"); return None
        try:
            cfg = json.loads(raw)
            ok = all(k in cfg for k in REQUIRED_CFG) and float(cfg["max_leverage"]) <= 1.0
        except ValueError:
            ok = False
        if not ok:
            self._halt("config_invalid"); return None
        return cfg

    def _halt(self, reason):
        self.j.halt(self.clock.now(), reason)

    @property
    def halted(self):
        return bool(self.j.halts())

    def halt_reasons(self):
        return self.j.halts()

    def _save(self):
        self.j.save(dict(position=self.position, closed=self.closed,
                         last_loss_notional=self.last_loss_notional, cum=self.cum,
                         profile=self.active_profile))

    # ---- inputs
    def on_mark(self, symbol, mark):
        if mark is None or not isinstance(mark, (int, float)) or not math.isfinite(mark) or mark <= 0:
            self._halt("bad_data"); return
        self.marks[symbol] = (float(mark), self.clock.now())

    def on_http_status(self, code):
        if code in (429, 418):
            self._halt("http_%d" % code)

    def on_order_update(self, cid, state):
        if not self.j.has_cid(cid):
            self._halt("unknown_order")
        elif state not in KNOWN_STATES:
            self._halt("unknown_order_state")

    def on_regime(self, regime):
        if self.cfg is None or regime != self.cfg["allowed_regime"]:
            self._halt("regime_transition")

    def _fresh_mark(self, symbol):
        m = self.marks.get(symbol)
        if m is None:
            self._halt("missing_data"); return None
        if self.clock.now() - m[1] > self.cfg["stale_after_s"]:
            self._halt("stale_data"); return None
        return m[0]

    # ---- fixture / profiles
    def _spec(self, symbol):
        """Return (values, None) if every used field is VERIFIED with a value, else (None, reason)."""
        fx = self.fix
        if not fx or not fx.get("source") or not fx.get("timestamp"):
            return None, "fixture_missing_source"
        spec = fx.get("symbols", {}).get(symbol)
        if spec is None:
            return None, "fixture_missing_symbol"
        vals = {}
        for k in USED_FIELDS:
            e = spec.get(k)
            if not isinstance(e, dict) or e.get("status") != "VERIFIED":
                return None, "fixture_unverified:" + k
            if e.get("value") is None:
                return None, "fixture_missing_" + k
            vals[k] = e["value"]
        return vals, None

    def _stress_pct(self):
        if self.active_profile == "default":
            return self.cfg["stress_rt_pct"]
        return self.cfg["profiles"][self.active_profile]["stress_rt_pct"]

    def enable_profile(self, name):
        if self.cfg is None or name not in self.cfg.get("profiles", {}):
            return _no("unknown_profile")
        syms = (self.fix or {}).get("symbols") or {}
        if not syms:
            return _no("fixture_unverified:empty")
        for sym in sorted(syms):
            _, why = self._spec(sym)
            if why:
                return _no("fixture_unverified:%s:%s" % (sym, why))
        self.active_profile = name
        self._save()
        return dict(ok=True, reason="profile_enabled")

    # ---- helpers
    def liq_price(self, symbol, side, entry, leverage=1.0):
        """ESTIMATE incl. liquidation fee; uses fixture MMR/LF values (status enforced at open)."""
        spec = ((self.fix or {}).get("symbols") or {}).get(symbol) or {}
        try:
            mmr = float(spec["maintenance_margin_rate"]["value"]); lf = float(spec["liquidation_fee"]["value"])
        except (KeyError, TypeError, ValueError):
            return None
        s = SIDES[side]
        return max(0.0, entry * (1 - s / leverage) / (1 - s * (mmr + lf)))

    def unrealized(self):
        p = self.position
        if not p or p["symbol"] not in self.marks:
            return 0.0
        return SIDES[p["side"]] * p["qty"] * (self.marks[p["symbol"]][0] - p["entry"])

    def realized_net(self):
        return sum(t["net"] for t in self.closed)

    def holding_s(self):
        return self.clock.now() - self.position["opened_at"] if self.position else 0

    def _snapshot(self):
        eq = self.cum["gross"] - self.cum["fees"] + self.cum["funding"] + self.unrealized()
        self.j.event(self.clock.now(), "eq", eq)

    def _fee(self, qty, price):
        f = self.position["taker_fee"] * qty * price
        self.position["fees"] += f; self.cum["fees"] += f
        self.j.event(self.clock.now(), "fee", f)

    # ---- orders
    def open(self, cid, symbol, side, qty, price, stop, leverage=1):
        if self.halted or self.cfg is None:
            return _no("halted")
        if self._fresh_mark(symbol) is None:
            return _no("data")
        if not self.j.claim_cid(cid, self.clock.now()):
            return _no("duplicate_cid")
        if self.position:
            return _no("position_open")
        if side not in SIDES:
            return _no("bad_side")
        if leverage > 1 or leverage > self.cfg["max_leverage"]:
            return _no("leverage_gt_1")
        if stop is None:
            return _no("stop_required")
        spec, why = self._spec(symbol)
        if why:
            return _no(why)
        step = Decimal(str(spec["step_size"]))
        q = float((Decimal(str(qty)) // step) * step)          # round DOWN, never up
        notional = q * price
        if q < float(spec["min_qty"]) - EPS:
            return _no("below_min_qty", qty=q)
        if q <= 0 or notional < float(spec["min_notional"]) - EPS:
            return _no("below_min_notional", qty=q)
        tick = Decimal(str(spec["tick_size"]))
        if Decimal(str(price)) % tick != 0 or Decimal(str(stop)) % tick != 0:
            return _no("off_tick")
        if notional > self.equity + EPS:
            return _no("notional_gt_equity")
        if self.last_loss_notional is not None and notional > self.last_loss_notional + EPS:
            return _no("martingale")
        s = SIDES[side]
        if (stop - price) * s >= 0:
            return _no("stop_wrong_side")
        lp = self.liq_price(symbol, side, price, leverage)
        if (s == 1 and stop <= lp) or (s == -1 and stop >= lp):
            return _no("liquidation_before_stop", liq=lp)
        pct = (self.cfg["gap_allowance_pct"] + self._stress_pct() + self.cfg["funding_allowance_pct"]) / 100.0
        worst = q * abs(price - stop) + notional * pct
        if worst > self.cfg["max_loss_usd"] + EPS:
            return _no("worst_case_gt_cap", worst_case=worst)
        self.position = dict(entry_cid=cid, symbol=symbol, side=side, qty=q, entry=float(price), stop=float(stop),
                             opened_at=self.clock.now(), taker_fee=float(spec["taker_fee"]), fees=0.0,
                             funding=0.0, gross=0.0, fills=1, notional=notional, liq_est_UNVERIFIED=lp)
        self._fee(q, price)
        self._save(); self._snapshot()
        return dict(ok=True, reason="opened", qty=q, worst_case=worst, liq=lp)

    def exit_fill(self, cid, qty, price, reason="manual"):
        """Reduce-only exit fill; allowed while halted (risk-reducing)."""
        if not self.j.claim_cid(cid, self.clock.now()):
            return _no("duplicate_cid")
        return self._exit(qty, price, reason)

    def _exit(self, qty, price, reason):
        p = self.position
        if not p or qty <= 0 or qty > p["qty"] + EPS:
            return _no("reduce_only_violation")
        g = SIDES[p["side"]] * qty * (price - p["entry"])
        p["gross"] += g; self.cum["gross"] += g
        self.j.event(self.clock.now(), "realized", g)
        self._fee(qty, price)
        p["fills"] += 1
        p["qty"] = 0.0 if abs(p["qty"] - qty) < 1e-9 else p["qty"] - qty
        if p["qty"] == 0.0:
            net = p["gross"] - p["fees"] + p["funding"]
            self.closed.append(dict(entry_cid=p["entry_cid"], side=p["side"], gross=p["gross"], fees=p["fees"],
                                    funding=p["funding"], net=net, fills=p["fills"], exit_reason=reason,
                                    held_s=self.clock.now() - p["opened_at"], notional=p["notional"]))
            self.last_loss_notional = p["notional"] if net < 0 else None
            self.position = None
            if -net > self.cfg["max_loss_usd"] + EPS:
                self._halt("loss_cap_breach")
        self._save(); self._snapshot()
        return dict(ok=True, reason="filled")

    def _auto_exit(self, mark, reason):
        n = len(self.closed) + 1
        cid = "%s-auto%d-%s" % (self.position["entry_cid"], n, reason)
        self.j.claim_cid(cid, self.clock.now())
        return self._exit(self.position["qty"], mark, reason)

    def apply_funding(self, rate):
        p = self.position
        if not p:
            return 0.0
        m = self.marks.get(p["symbol"])
        if m is None or self.clock.now() - m[1] > self.cfg["stale_after_s"]:
            self._halt("funding_stale_data")                   # E7: persisted halt, never a silent 0.0
            return None
        mark = m[0]
        amt = -SIDES[p["side"]] * p["qty"] * mark * rate
        p["funding"] += amt; self.cum["funding"] += amt
        self.j.event(self.clock.now(), "funding", amt)
        self._save(); self._snapshot()
        return amt

    def tick(self):
        p = self.position
        if not p or self.cfg is None:
            return
        mark = self._fresh_mark(p["symbol"])
        if mark is None:
            return
        s = SIDES[p["side"]]
        if (mark - p["stop"]) * s <= 0:
            return self._auto_exit(mark, "stop")               # gap: fills at mark, not stop
        loss = -(p["gross"] + s * p["qty"] * (mark - p["entry"]) - p["fees"] + p["funding"]
                 - p["taker_fee"] * p["qty"] * mark)
        if loss >= self.cfg["max_loss_usd"] - EPS:
            return self._auto_exit(mark, "loss_cap")
        if self.clock.now() - p["opened_at"] >= self.cfg["max_hold_s"]:
            return self._auto_exit(mark, "max_hold")
        self._snapshot()

    # ---- reporting
    def daily_report(self, day_start_utc):
        t0 = day_start_utc - (day_start_utc % 86400); t1 = t0 + 86400
        r = dict(day_start_utc=t0, realized=0.0, fees=0.0, funding=0.0, unrealized=0.0, drawdown=0.0)
        peak = None
        for _, kind, amt in self.j.events(t0, t1):
            if kind == "eq":
                peak = amt if peak is None else max(peak, amt)
                r["drawdown"] = max(r["drawdown"], peak - amt)
            else:
                r[{"realized": "realized", "fee": "fees", "funding": "funding"}[kind]] += amt
        if t0 <= self.clock.now() < t1:
            r["unrealized"] = self.unrealized()
        r["net"] = r["realized"] + r["unrealized"] - r["fees"] + r["funding"]
        return r
