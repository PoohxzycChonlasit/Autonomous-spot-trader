"""G-07 standalone event-driven paper/replay runtime (T-058 design v4, T-057 bankroll_risk_spec_v3).

ENGINEERING ONLY. Paper/replay; no network; injected clock (never the wall clock). No sessions, no
loss-count shutdown: MONITOR (marks, stops, journal, heartbeat) runs under every HALT; only
ORDER_PERMISSION (= AND of gates G1-G11 + G8b) blocks NEW entries. Exits are never gated.
All limits are read from sha-locked config files; a checksum mismatch refuses start."""
import hashlib, json, math, os
from paperbot.config import Mode, require_sim_mode
from paperbot.core.lifecycle_v4 import NetworkTimeout, client_order_id
from paperbot.core.virtual_ledger_r3 import AGG_RISK_CAP
from paperbot.risk import RiskConfigError, verify_risk_config
from .journal import ChainJournal, apply, atomic_write, canonical, iso_utc
from .health import StreamHealth, OK, STALE, bar_gap
from .validation import validate_day
from .funding_vision import load_vision_funding

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
RISK_CONFIG = os.path.join(REPO, "futures", "risk_config.json")
RUNTIME_CONFIG = os.path.join(HERE, "runtime_config.json")
STRATEGY_CONFIG = os.path.join(HERE, "strategy_T055_v3.json")
LABEL = "NOT A PROFIT FORECAST"
SIGNAL_STATUS = "UNVALIDATED_SIGNAL"
FLAG_KEYS = ("daily_loss_halt_enabled", "dd_controls_enabled", "ruin_floor_enabled")
SIDE = {"LONG": 1, "SHORT": -1}


class RefuseStart(RuntimeError):
    pass


class ApprovalRefused(RuntimeError):
    pass


def load_locked(path):
    try:
        raw = open(path, "rb").read()
        want = open(path + ".sha256").read().split()[0].strip().lower()
    except (OSError, IndexError):
        raise RefuseStart("locked config missing: %s" % path)
    if hashlib.sha256(raw).hexdigest() != want:
        raise RefuseStart("locked config sha256 mismatch: %s" % path)
    return json.loads(raw)


def hhmm(s):
    h, m = s.split(":"); return int(h) * 60 + int(m)


def minute_of_day(t):
    return (int(t) % 86400) // 60


def buffer_pct(risk_cfg):
    """H3 sizing buffer (fraction): stress RT + gap + funding allowance. SIZING ONLY, never charged in P&L."""
    return (risk_cfg["stress_rt_pct"] + risk_cfg["gap_allowance_pct"] + risk_cfg["funding_allowance_pct"]) / 100.0


def check_order(risk_cfg, notional, stop_pct):
    """Hard per-order limits, all read from futures/risk_config.json. None = ok, else reject reason."""
    if notional > float(risk_cfg["max_notional_usd"]) + 1e-9:
        return "notional_above_cfg_max"
    if notional < float(risk_cfg["min_notional_usd"]) - 1e-9:
        return "notional_below_cfg_min"
    if abs(stop_pct * 100 - risk_cfg["stop_min_pct"]) > 1e-9 or abs(stop_pct * 100 - risk_cfg["stop_max_pct"]) > 1e-9:
        return "stop_not_fixed"
    if notional * (stop_pct + buffer_pct(risk_cfg)) > float(risk_cfg["max_loss_usd"]) + 1e-9:
        return "worst_case_gt_cap"
    return None


def size_from_equity(equity, mark, symbol, risk_cfg, rt_cfg, edge_factor, risk_mult=1.0, open_risk=0.0):
    """T-057 v3 sec 1, ordered min, reduce-only. Leverage is not an input (locked max_leverage).
    Limits come only from futures/risk_config.json; aggregate cap is r3's AGG_RISK_CAP."""
    if symbol == "BTCUSDT":
        return {"status": "INFEASIBLE", "reason": "H13: 50 x 1.95% = 0.975 > 0.50"}
    if symbol not in rt_cfg["allowed_symbols"]:
        return {"status": "INFEASIBLE", "reason": "symbol_not_allowed"}
    stop = risk_cfg["stop_max_pct"] / 100.0
    buf = buffer_pct(risk_cfg)
    cap = float(risk_cfg["max_loss_usd"])
    rb = min(rt_cfg["risk_pct"] * equity, cap) * risk_mult
    n = min(rb / (stop + buf), cap / (stop + buf), float(risk_cfg["max_notional_usd"]),
            equity * float(risk_cfg["max_leverage"]))
    n5 = max(0.0, min(1.0, edge_factor)) * n
    step = rt_cfg["qty_step"]
    qty = math.floor(n5 / (mark * step) + 1e-9) * step
    qty = round(qty, 9); notional = round(qty * mark, 9)
    worst = notional * (stop + buf)
    out = {"risk_budget": rb, "stop_pct": stop, "qty": qty, "notional": notional, "n_pre_edge": n, "worst_case": worst}
    if n5 <= 0:
        return dict(out, status="SKIP", reason="edge_factor_0")
    if notional < float(risk_cfg["min_notional_usd"]) - 1e-9:
        return dict(out, status="SKIP", reason="notional_below_min_never_round_up")
    bad = check_order(risk_cfg, notional, stop)
    if bad:
        return dict(out, status="SKIP", reason=bad)
    if open_risk + worst > float(AGG_RISK_CAP) + 1e-9:
        return dict(out, status="SKIP", reason="aggregate_risk_gt_%s" % AGG_RISK_CAP)
    return dict(out, status="OK", reason="ok")


class PaperBroker:
    """In-process paper fills. fault(cid) -> 'timeout' injects a lost ack (order state unknown)."""

    def __init__(self, fault=None):
        self.fault = fault; self.submits = {}; self.orders = {}

    def submit(self, cid, side, qty, price):
        self.submits[cid] = self.submits.get(cid, 0) + 1
        if self.fault and self.fault(cid) == "timeout":
            self.orders[cid] = {"status": "PENDING", "price": price}
            raise NetworkTimeout("ack lost for %s" % cid)
        self.orders[cid] = {"status": "FILLED", "price": price}
        return price

    def query(self, cid):
        o = self.orders.get(cid)
        return None if o is None or o["status"] == "PENDING" else dict(o)

    def resolve(self, cid, status):        # test hook: venue state becomes known
        self.orders[cid]["status"] = status


class Runtime:
    def __init__(self, state_dir, clock, mode="PAPER", symbol="ETHUSDT", interval=60, equity=100.0, signal=None,
                 broker=None, risk_config=RISK_CONFIG, runtime_config=RUNTIME_CONFIG,
                 strategy_config=STRATEGY_CONFIG, engineering_edge_factor=None, seed=0, soak=False, run_meta=None):
        self.cfg = load_locked(runtime_config)
        self.flags = {k: bool(self.cfg[k]) for k in FLAG_KEYS}
        uot = self.cfg.get("unknown_order_terminal", False)
        if not isinstance(uot, bool):
            raise RefuseStart("unknown_order_terminal must be a boolean")
        if soak and uot is not True:                                     # soak may only tighten
            raise RefuseStart("soak requires unknown_order_terminal=true (UNKNOWN/451 => permanent HALTED)")
        self.unknown_terminal = uot
        self.soak = bool(soak)          # soak-only audit records (MIN_EQUITY, RECONCILE, entry equity); non-soak journal unchanged
        if Mode(mode) not in (Mode.PAPER, Mode.REPLAY) and not all(self.flags.values()):
            raise RefuseStart("owner disable flags are valid only in PAPER/REPLAY: %s" % self.flags)
        self.mode = require_sim_mode(mode)                                   # G1
        self.risk_cfg = load_locked(risk_config)
        self.strat = load_locked(strategy_config)                            # G2 source
        self.funding_source = self.cfg.get("funding_source", "assumed_replay")
        self.funding_table = None
        if self.funding_source == "actual_vision":
            try:
                self.funding_table, self.funding_meta = load_vision_funding(
                    self.cfg["funding_vision_dir"], self.cfg["funding_vision_sha256sums"],
                    self.cfg["funding_vision_sha256sums_sha256"], int(self.cfg["funding_vision_end_exclusive"]))
            except (OSError, ValueError, KeyError) as e:
                raise RefuseStart("funding data (actual_vision) failed verification: %s" % e)
        if float(self.risk_cfg.get("max_leverage", 0)) != 1.0:               # G9
            raise RefuseStart("max_leverage must be 1 (H9)")
        if self.risk_cfg.get("stop_min_pct") != self.risk_cfg.get("stop_max_pct"):
            raise RefuseStart("stop must be fixed (H2): stop_min_pct != stop_max_pct")
        try:
            self.r3_digest = verify_risk_config(symbols=self.cfg["allowed_symbols"])   # Futures limits + ETH only + core integrity
        except RiskConfigError as e:
            raise RefuseStart("verify_risk_config failed: %s" % e)
        self.entry_start, self.entry_end = hhmm(self.strat["entry_start_utc"]), hhmm(self.strat["entry_end_utc"])
        self.flat_by = hhmm(self.strat["flat_by_utc"])
        self.clock, self.symbol, self.interval, self.signal = clock, symbol, int(interval), signal
        self.broker = broker or PaperBroker()
        self.edge = self.cfg["edge_factor"] if engineering_edge_factor is None else float(engineering_edge_factor)
        self.engineering = engineering_edge_factor is not None
        os.makedirs(state_dir, exist_ok=True)
        self.dir = state_dir
        self.hb_path = os.path.join(state_dir, "heartbeat.jsonl")
        self.health_path = os.path.join(state_dir, "health.json")
        self.approvals_path = os.path.join(state_dir, "approvals.json")
        self.j = ChainJournal(os.path.join(state_dir, "journal.sqlite"))
        self.health = StreamHealth(self.interval, self.cfg, seed=seed)
        self.resync_fn = None
        self.mark = None
        self.ready = False                     # ORDER_PERMISSION starts CLOSED after every (re)start
        self._n = 0
        ok, why = self.j.verify()
        self.state = self.j.replay()
        if ok:
            ok, why = self.j.check_snapshot(self.state)
        self.integrity = (ok, why)
        self.hb_seq, self.last_hb = self._hb_tail()
        now = self.clock.now()
        if not ok:
            self._halt("G5", "journal_integrity:" + why, clearable="owner", halt_id="G5:integrity:%d" % now)
        if self.state["start"] is None:
            sp = {"equity": float(equity), "symbol": symbol, "mode": self.mode.value}
            if self.soak:
                sp.update(soak=True, run_meta=run_meta)
            self._ev("START", sp)
        self._mem_min = (self.state["min_equity"], self.state["min_equity_ts"])
        lot = self.state["last_open_time"]
        self.prev = {"open_time": lot} if lot is not None else None
        self.cur_day = (lot + self.interval) // 86400 if lot is not None else None
        if self.state["position"]:
            self._ev("DECISION", {"kind": "stop_rearmed", "stop": self.state["position"]["stop"]},
                     event_id="rearm:%s:%d" % (self.state["position"]["cid"], now))

    # ---------- journal helpers
    def _ev(self, kind, payload, event_id=None):
        payload = json.loads(canonical(payload))
        seq = self.j.append(self.clock.now(), kind, payload, event_id)
        if seq is not None:
            apply(self.state, kind, payload)
            self.j.write_snapshot(self.state)
        return seq

    def _uid(self, tag):
        self._n += 1
        return "%s:%d:%d:%d" % (tag, self.clock.now(), self.state["anomalies"], self._n)

    def _anomaly(self, kind, **detail):
        self._ev("ANOMALY", dict(detail, kind=kind), event_id=self._uid("anom:" + kind))

    def _halt(self, gate, reason, clearable="approval", day=None, halt_id=None):
        hid = halt_id or "%s:%s:%d" % (gate, reason, self.clock.now())
        self._ev("HALT", {"halt_id": hid, "gate": gate, "reason": reason, "day": day, "clearable": clearable},
                 event_id="halt:" + hid)
        return hid

    # ---------- derived state
    def today(self):
        return self.clock.now() // 86400

    def active_halts(self):
        out = {}
        for hid, h in self.state["halts"].items():
            if h["cleared"]:
                continue
            if h["gate"] == "G4" and h["day"] != self.today():
                continue                                        # daily halt expires at UTC 00:00 only
            out[hid] = h
        return out

    def unrealized(self):
        p = self.state["position"]
        if not p or self.mark is None:
            return 0.0
        return (self.mark - p["entry"]) * p["qty"] * SIDE[p["side"]]

    def equity(self):
        return self.state["wallet"] + self.unrealized()

    def dd_pct(self):
        h = self.state["hwm"]
        return (h - self.equity()) / h * 100.0 if h else 0.0

    def fee(self, qty, price):
        """Charged cost: stress round trip (risk_config stress_rt_pct 0.40%) / 2 per side. Used in P&L and G4."""
        return qty * price * self.risk_cfg["stress_rt_pct"] / 2 / 100.0

    def base_cost_info(self, qty, price):
        """Base round trip 0.20% / 2 per side. INFORMATIONAL ONLY, never charged."""
        return qty * price * self.cfg["base_rt_cost_pct"] / 2 / 100.0

    def open_risk(self):
        p = self.state["position"]
        return p["notional"] * (p["stop_pct"] + buffer_pct(self.risk_cfg)) if p else 0.0

    # ---------- funding (wallet/G4: paid negative, received positive)
    def _funding(self, rate, fts, mode, **extra):
        p = self.state["position"]
        if not p or p["ts"] >= fts:
            return
        mark = self.mark if self.mark is not None else p["entry"]
        last_close = self.prev["open_time"] + self.interval if self.prev and self.prev.get("open_time") is not None else None
        # pre-gap mark: funding time more than one interval after the last processed bar close
        extra["mark_source"] = "last_known" if last_close is not None and fts > last_close + self.interval else "bar_close"
        extra["mark"] = mark
        notional = p["qty"] * mark
        signed = mode in ("actual", "actual_vision")
        amount = -notional * rate * SIDE[p["side"]] if signed else -notional * rate
        shadow = -notional * float(self.cfg["replay_funding_rate_per_8h"])     # assumed_replay, side by side
        self._ev("FUNDING", dict(extra, cid=p["cid"], funding_ts=fts, rate=rate, mode=mode, notional=notional,
                                 amount=amount, shadow_assumed_replay=shadow, day=str(fts // 86400)),
                 event_id="funding:%s:%d" % (p["cid"], fts))
        self._daily_check(fts // 86400)                                  # attributed to the funding timestamp's UTC day

    def on_funding(self, rate, funding_ts=None):
        """Actual funding print (e.g. replayed fundingRate file). rate>0: LONG pays, SHORT receives."""
        fts = int(funding_ts if funding_ts is not None else self.clock.now())
        self._funding(float(rate), fts, "actual")

    def _assumed_funding(self):
        """Replay without funding data: at each 8h funding time (00/08/16 UTC) crossed while open, charge
        replay_funding_rate_per_8h x notional as PAID regardless of side (conservative). Actual prints win
        (same event_id, first one recorded)."""
        p = self.state["position"]
        if not p:
            return
        iv = int(self.cfg["funding_interval_s"]); f = (int(p["ts"]) // iv + 1) * iv
        while f <= self.clock.now():
            if self.funding_table is None:
                self._funding(float(self.cfg["replay_funding_rate_per_8h"]), f, "assumed_replay")
            elif f in self.funding_table:
                self._funding(self.funding_table[f], f, "actual_vision")
            elif self.cfg.get("funding_fallback") == "stop":
                self._halt("G5", "funding_data_unavailable", clearable="owner", halt_id="G5:funding:%d" % f)
            else:                                                        # labelled fallback, never interpolated
                self._funding(float(self.cfg["replay_funding_rate_per_8h"]), f, "assumed_replay",
                              fallback=True, fallback_reason="no_vision_data_at_ts")
            f += iv

    def closed_gates(self, bar=None, backlog=False, fresh=True):
        g, now = [], self.clock.now()
        if self.mode.value not in ("PAPER", "REPLAY"):
            g.append("G1")
        mod = minute_of_day(now)
        if not (self.entry_start <= mod <= self.entry_end):
            g.append("G2")
        day_blocked = bar is not None and str(bar["open_time"] // 86400) in self.state["blocked_days"]
        if self.health.state != OK or not fresh or backlog or not self.ready or day_blocked:
            g.append("G3")
        act = self.active_halts().values()
        if any(h["gate"] == "G4" for h in act):
            g.append("G4")
        if any(h["gate"] == "G5" for h in act):
            g.append("G5")
        if any(h["gate"] == "G6" for h in act) or self.state["risk_mult"] <= 0:
            g.append("G6")
        if self.symbol not in self.cfg["allowed_symbols"]:
            g.append("G8")
        if self.state["position"] is not None:
            g.append("G8b")
        if float(self.risk_cfg["max_leverage"]) != 1.0:
            g.append("G9")
        if any(i["status"] == "UNKNOWN" for i in self.state["intents"].values()) or \
                any(h["gate"] == "G11" for h in act):
            g.append("G11")
        if any(h["gate"] == "G12" for h in act):                         # T-057 $90 ruin floor (flag)
            g.append("G12")
        return g

    # ---------- events
    def _roll(self):
        today = self.today()
        if self.cur_day is None:
            self.cur_day = today; return
        while self.cur_day < today:
            d = str(self.cur_day)
            if d not in self.state["reports"]:
                rep = {"day": d, "day_start_utc": iso_utc(self.cur_day * 86400), "realized_net": self.state["day_net"].get(d, 0.0),
                       "fees_stress_040": self.state["day_fees"].get(d, 0.0),
                       "cost_base_020_info": self.state["day_base_info"].get(d, 0.0),
                       "funding": self.state["day_funding"].get(d, 0.0),
                       "funding_modes": self.state["day_funding_modes"].get(d, []),
                       "funding_booked_mode": self.funding_source,
                       "funding_actual_vision": self.state["day_funding_vision"].get(d, 0.0) if self.funding_table is not None else None,
                       "funding_assumed_replay": self.state["day_funding_shadow"].get(d, 0.0),
                       "realized_net_assumed_replay": self.state["day_net"].get(d, 0.0) - self.state["day_funding"].get(d, 0.0)
                                                      + self.state["day_funding_shadow"].get(d, 0.0),
                       "funding_comparison_label": "SIDE_BY_SIDE_NOT_COMPARABLE_AS_EDGE_EVIDENCE",
                       "signal_status": SIGNAL_STATUS, "flags": self.flags,
                       "stale_mark_trades": self.state["day_stale"].get(d, 0),
                       "stale_mark_net": self.state["day_stale_net"].get(d, 0.0),
                       "run_status": self.state["run_status"],
                       "total_equity_on_mark": self.equity(), "wallet_balance": self.state["wallet"],
                       "hwm": self.state["hwm"], "drawdown_pct": self.dd_pct(), "label": LABEL,
                       "display_tz": "Asia/Bangkok (UTC+7)"}
                self._ev("DAILY_REPORT", rep, event_id="report:" + d)
            self.cur_day += 1
            self._ev("DECISION", {"kind": "day_roll", "day": str(self.cur_day)}, event_id="roll:%d" % self.cur_day)

    def load_day(self, day, rows):
        """Validation stage before the engine; runs on every loaded day."""
        v = validate_day(rows, self.cfg["dup_block_ratio"])
        self._ev("DECISION", {"kind": "data_validation", "day": str(day), "rows": v["rows"], "dups": v["dups"],
                              "ratio": v["ratio"]}, event_id=self._uid("dval:%s" % day))
        if v["blocked"]:
            self._ev("DATA_BLOCKED", {"day": str(day), "ratio": v["ratio"]}, event_id="blocked:%s" % day)
        return v

    def run_replay(self, source):
        allbars = []
        self.resync_fn = lambda a, b: source.resync(a, b, allbars)
        for day, rows in source.day_iter():
            v = self.load_day(day, rows)
            allbars.extend(v["bars"])
            for b in v["bars"]:
                if b["open_time"] in source.drop:
                    continue
                self.clock.set(b["open_time"] + self.interval)
                self.on_bar(b)

    def on_bar(self, bar, backlog=False):
        now = self.clock.now()
        self._assumed_funding()             # missed funding times first, so each lands on its own UTC day before roll
        self._roll()
        prev = self.prev
        if prev is not None and bar["open_time"] <= prev["open_time"]:
            self._anomaly("duplicate_or_out_of_order_bar", open_time=bar["open_time"])
            self._heartbeat(); return
        gap = bar_gap(prev, bar, self.interval)
        if gap and not backlog:
            self._anomaly("stream_gap", gap_kind=gap["kind"], **{k: v for k, v in gap.items() if k != "kind"})
            self.health.begin_resync()
            if self.resync_fn and gap["kind"] == "open_time":  # agg-id gaps cannot be backfilled offline
                for b in self.resync_fn(prev["open_time"], bar["open_time"]):
                    self.on_bar(b, backlog=True)
                    self.clock.set(now)
        self._ev("BAR", {"open_time": bar["open_time"], "close": bar["close"]}, event_id="bar:%d" % bar["open_time"])
        self.prev = bar; self.mark = float(bar["close"])
        self.health.observe_event(now)
        self._assumed_funding()
        self._manage_position(bar, prev)
        self._risk_checks()
        lag = now - (bar["open_time"] + self.interval)
        fresh = lag <= self.cfg["max_event_lag_intervals"] * self.interval and not backlog
        quality = not bar.get("agg_gaps")
        if bar.get("agg_gaps"):
            self._anomaly("agg_id_gap_in_bar", open_time=bar["open_time"], n=bar["agg_gaps"])
        if not fresh and not backlog:
            if self.health.state == OK:
                self.health.state = STALE
            self.health.confirm = 0
        elif fresh and quality:
            self.health.good_bar()
        elif not quality:
            self.health.confirm = 0
            if self.health.state == OK:
                self.health.state = STALE
        self._reconcile_unknown()
        if self.signal is not None:
            side = self.signal(bar, self)
            if side == "EXIT":                                   # strategy exit: reduce-only, never gated
                if self.state["position"]:
                    self._exit(self.mark, "signal_exit")
            elif side:
                self._try_entry(side, bar, backlog, fresh)
        if not self.ready and fresh and not backlog and self.integrity[0]:
            self.ready = True
            self._ev("DECISION", {"kind": "restart_complete"}, event_id="ready:%d" % now)
        self._heartbeat()

    def on_silence(self):
        acts = self.health.on_silence(self.clock.now())
        for a in acts:
            self._ev("DECISION", {"kind": "health", "action": a, "state": self.health.state,
                                  "delay": self.health.delays[-1] if a == "RECONNECT" else None},
                     event_id=self._uid("health"))
        self._assumed_funding()
        self._manage_flat(stale=True)                                    # no bar: only the last-known mark exists
        self._heartbeat()
        return acts

    def on_http_status(self, code):
        if int(code) == 451:
            self._halt("G5", "http_451_terminal_no_retry", clearable="never", halt_id="G5:http451")
            self._ev("RUN_STATUS", {"status": "HALTED", "why": "http_451", "stale_mark_trades": self.state["stale_mark_trades"]},
                     event_id="runstatus:halted:http451")

    # ---------- position management (never gated)
    def _late_flat_due(self, prev, bar):
        """A flat-by time lies in (last processed bar close, this bar's open]: skipped by a gap."""
        if prev is None or prev.get("open_time") is None:
            return False
        last_close = prev["open_time"] + self.interval
        day = last_close // 86400
        while day * 86400 <= bar["open_time"]:
            f = day * 86400 + self.flat_by * 60
            if last_close < f <= bar["open_time"]:
                return True
            day += 1
        return False

    def _manage_position(self, bar, prev=None):
        p = self.state["position"]
        if p and self._late_flat_due(prev, bar):
            self._exit(bar["open"], "late_flat")                         # first real price after the gap
            return
        if p:
            if p["side"] == "LONG":
                if bar["open"] <= p["stop"]:
                    self._exit(bar["open"], "gap_through_stop")
                elif bar["low"] <= p["stop"]:
                    self._exit(p["stop"], "stop")
            else:
                if bar["open"] >= p["stop"]:
                    self._exit(bar["open"], "gap_through_stop")
                elif bar["high"] >= p["stop"]:
                    self._exit(p["stop"], "stop")
        self._manage_flat()

    def _manage_flat(self, stale=False):
        if self.state["position"] and minute_of_day(self.clock.now()) >= self.flat_by and self.mark is not None:
            if stale:
                self._exit(self.mark, "late_flat_stale_mark", exit_source="last_known_mark", price_estimated=True)
            else:
                self._exit(self.mark, "session_flat_%s" % self.strat["flat_by_utc"])

    def _exit(self, price, reason, exit_source="bar", price_estimated=False):
        p = dict(self.state["position"]); price = float(price)
        gross = (price - p["entry"]) * p["qty"] * SIDE[p["side"]]
        self._ev("FILL", {"cid": p["cid"], "leg": "close", "side": p["side"], "qty": p["qty"], "price": price,
                          "gross": gross, "fee": self.fee(p["qty"], price),
                          "base_cost_info": self.base_cost_info(p["qty"], price), "day": str(self.today()), "reason": reason,
                          "exit_source": exit_source, "price_estimated": price_estimated},
                 event_id="fill:%s:close" % p["cid"])
        if self.soak:
            self._reconcile("close", p["cid"], price)
        self._daily_check()
        self._risk_checks()
        self._trade_metrics(p, reason, exit_source, price_estimated)
        if price_estimated:
            n = self.state["stale_mark_trades"] + 1
            self._ev("RUN_STATUS", {"status": "DATA_DEGRADED", "stale_mark_trades": n, "cid": p["cid"],
                                    "why": "session flat closed at last-known mark (no bars); estimated price"},
                     event_id="runstatus:%d" % n)

    def rolling_net(self, days=7):
        t = self.today()
        return sum(self.state["day_net"].get(str(d), 0.0) for d in range(t - days + 1, t + 1))

    def _would(self):
        d = str(self.today()); dd = self.dd_pct(); c = self.cfg
        return {"g4_would_close": self.state["day_net"].get(d, 0.0) <= -float(c["daily_loss_usd"]) + 1e-12,
                "g6_would_mult": 0.0 if dd >= c["dd_halt_pct"] - 1e-12 else (0.5 if dd >= c["dd_reduce_pct"] - 1e-12 else 1.0),
                "ruin_would_halt": self.equity() < float(c["ruin_floor_usd"]) - 1e-12}

    def summary(self):
        """Run summary. Trades closed at an estimated (stale) price are excluded from main stats/expectancy."""
        tm = [m for _, _, m in self.j.events("TRADE_METRICS")]
        main = [m["trade_net"] for m in tm if not m.get("price_estimated")]
        bad = [m["trade_net"] for m in tm if m.get("price_estimated")]
        s = {"main": {"trades": len(main), "net": sum(main), "expectancy": sum(main) / len(main) if main else None,
                      "wins": sum(1 for x in main if x > 0), "losses": sum(1 for x in main if x < 0)},
             "stale_mark": {"trades": len(bad), "net": sum(bad), "note": "estimated exit price; excluded from main"},
             "run_status": self.state["run_status"], "signal_status": SIGNAL_STATUS, "label": LABEL,
             "min_equity": self.min_equity()[0],
             "min_equity_ts_utc": iso_utc(self.min_equity()[1]) if self.min_equity()[1] is not None else None,
             "funding_booked_mode": self.funding_source, "flags": self.flags}
        self._ev("RUN_SUMMARY", s, event_id=self._uid("summary"))
        return s

    def _trade_metrics(self, p, reason, exit_source="bar", price_estimated=False):
        """Per-trade record with enough fields to recompute a 'with halts' counterfactual later."""
        d = str(self.today())
        m = {"cid": p["cid"], "reason": reason, "exit_source": exit_source, "price_estimated": price_estimated, "trade_net": self.state["last_trade_net"],
             "fees": p["open_fee"] + self.journal_close_fee(p["cid"]), "funding": p["funding"],
             "funding_modes": p["funding_modes"], "notional": p["notional"], "side": p["side"],
             "dd_pct": self.dd_pct(), "day": d, "day_net": self.state["day_net"].get(d, 0.0),
             "rolling_7d_net": self.rolling_net(7), "consecutive_losses": self.state["consecutive_losses"],
             "equity": self.equity(), "hwm": self.state["hwm"], "wallet": self.state["wallet"],
             "risk_mult": self.state["risk_mult"], "signal_status": SIGNAL_STATUS, "flags": self.flags}
        m.update(self._would())
        self._ev("TRADE_METRICS", m, event_id="metrics:" + p["cid"])

    def journal_close_fee(self, cid):
        r = self.j.db.execute("SELECT payload FROM chain WHERE event_id=?", ("fill:%s:close" % cid,)).fetchone()
        return json.loads(r[0])["fee"] if r else 0.0

    def _daily_check(self, day=None):
        day = self.today() if day is None else int(day); d = str(day)
        if self.state["day_net"].get(d, 0.0) <= -float(self.cfg["daily_loss_usd"]) + 1e-12:
            if not self.flags["daily_loss_halt_enabled"]:                  # owner decision: record only
                self._ev("DECISION", {"kind": "g4_disabled_would_close", "day": d,
                                      "day_net": self.state["day_net"][d]}, event_id="g4cf:" + d)
                return
            self._halt("G4", "daily_net_loss_ge_%.2f" % self.cfg["daily_loss_usd"], clearable="day_roll",
                       day=day, halt_id="G4:%s" % d)

    def min_equity(self):
        return (self.state["min_equity"], self.state["min_equity_ts"]) if self.soak else self._mem_min

    def _risk_checks(self):
        eq = self.equity()
        lo = self.min_equity()[0]
        if lo is None or eq < lo - 1e-12:                                                     # mark-based low
            if self.soak:
                self._ev("MIN_EQUITY", {"equity": eq, "ts": self.clock.now()}, event_id=self._uid("mineq"))
            else:
                self._mem_min = (eq, self.clock.now())                     # in-memory only: journal unchanged
        if eq > self.state["hwm"] + 1e-12:
            self._ev("HWM_UPDATE", {"hwm": eq}, event_id=self._uid("hwm"))
            if self.state["risk_mult"] == 0.5:
                self._ev("RISK_MULT", {"mult": 1.0, "why": "new_hwm"}, event_id=self._uid("rm"))
        dd = self.dd_pct()
        d = str(self.today())
        if self.equity() < float(self.cfg["ruin_floor_usd"]) - 1e-12:
            if self.flags["ruin_floor_enabled"]:
                self._halt("G12", "equity_below_ruin_floor_%s" % self.cfg["ruin_floor_usd"], clearable="owner",
                           halt_id="G12:ruin")
            else:
                self._ev("DECISION", {"kind": "ruin_floor_disabled_would_halt", "equity": self.equity()},
                         event_id="ruincf:" + d)
        if not self.flags["dd_controls_enabled"]:                          # owner decision: record only
            hw = "%.6f" % self.state["hwm"]
            if dd >= self.cfg["dd_reduce_pct"] - 1e-12:
                self._ev("DECISION", {"kind": "dd_reduce_disabled_would_apply", "dd": dd, "hwm": self.state["hwm"]},
                         event_id="ddcf2:" + hw)
            if dd >= self.cfg["dd_halt_pct"] - 1e-12:
                self._ev("DECISION", {"kind": "dd_halt_disabled_would_halt", "dd": dd, "hwm": self.state["hwm"]},
                         event_id="ddcf4:" + hw)
            return
        dd_halted = any(h["gate"] == "G6" for h in self.active_halts().values())
        if dd >= self.cfg["dd_halt_pct"] - 1e-12 and not dd_halted:
            self._ev("RISK_MULT", {"mult": 0.0, "why": "dd_ge_%s" % self.cfg["dd_halt_pct"], "dd": dd}, event_id=self._uid("rm"))
            self._halt("G6", "drawdown_ge_%.1fpct" % self.cfg["dd_halt_pct"], clearable="owner")
        elif dd >= self.cfg["dd_reduce_pct"] - 1e-12 and self.state["risk_mult"] == 1.0 and not dd_halted:
            self._ev("RISK_MULT", {"mult": 0.5, "why": "dd_ge_%s" % self.cfg["dd_reduce_pct"], "dd": dd}, event_id=self._uid("rm"))

    # ---------- entries
    def signal_id(self, bar, side):
        raw = "|".join([self.strat["strategy_id"], self.symbol, str(bar["open_time"]), side, self.strat["prereg_version"]])
        return hashlib.sha256(raw.encode()).hexdigest()

    def _try_entry(self, side, bar, backlog, fresh):
        sid = self.signal_id(bar, side)
        if self.j.has("claim:" + sid) or self.j.has("dec:" + sid):
            self._anomaly("duplicate_signal", signal_id=sid); return
        closed = self.closed_gates(bar, backlog, fresh)
        if closed:
            kind = "stale_signal" if (backlog or not fresh) else "entry_blocked"
            self._ev("DECISION", {"kind": kind, "signal_id": sid, "closed_gates": closed}, event_id="dec:" + sid)
            return
        sz = size_from_equity(self.equity(), self.mark, self.symbol, self.risk_cfg, self.cfg, self.edge,
                              self.state["risk_mult"], open_risk=self.open_risk())
        if sz["status"] != "OK":
            self._ev("DECISION", {"kind": "skip", "signal_id": sid, "sizing": sz,
                                  "label": "ENGINEERING_TEST" if self.engineering else None}, event_id="dec:" + sid)
            return
        price, qty = self.mark, sz["qty"]
        stop = price * (1 - sz["stop_pct"]) if side == "LONG" else price * (1 + sz["stop_pct"])
        cid = client_order_id(sid, self.symbol, side, qty, price)
        order = {"side": side, "qty": qty, "price": price, "stop": stop, "notional": sz["notional"], "stop_pct": sz["stop_pct"]}
        self._ev("CID_CLAIM", {"cid": cid, "signal_id": sid}, event_id="claim:" + sid)
        self._ev("INTENT", {"cid": cid, "status": "SUBMITTED", "order": order}, event_id="intent:%s:SUBMITTED" % cid)
        try:
            px = self.broker.submit(cid, side, qty, price)
        except NetworkTimeout:
            self._ev("INTENT", {"cid": cid, "status": "UNKNOWN", "since": self.clock.now(), "order": order},
                     event_id="intent:%s:UNKNOWN" % cid)
            if self.unknown_terminal:                                    # UNKNOWN = permanent halt, no retry/reconcile
                self._halt("G11", "unknown_order_terminal", clearable="never", halt_id="G11:terminal:" + cid)
                self._ev("RUN_STATUS", {"status": "HALTED", "why": "unknown_order", "cid": cid,
                                        "stale_mark_trades": self.state["stale_mark_trades"]},
                         event_id="runstatus:halted:" + cid)
            return
        self._open_fill(cid, order, px)

    def _open_fill(self, cid, order, px):
        fp = {"cid": cid, "leg": "open", "side": order["side"], "qty": order["qty"], "price": px,
              "stop": order["stop"], "notional": order["notional"], "fee": self.fee(order["qty"], px),
              "base_cost_info": self.base_cost_info(order["qty"], px), "ts": self.clock.now(),
              "stop_pct": order["stop_pct"],
              "day": str(self.today()), "label": "ENGINEERING_TEST" if self.engineering else None}
        if self.soak:                                                     # leverage audit: pre-entry equity + actual notional
            fp.update(equity=self.equity(), notional=float(order["qty"]) * float(px), sized_notional=order["notional"])
        self._ev("FILL", fp, event_id="fill:%s:open" % cid)
        self._ev("INTENT", {"cid": cid, "status": "FILLED", "order": order}, event_id="intent:%s:FILLED" % cid)
        if self.soak:
            self._reconcile("open", cid, px)
        self._daily_check()

    def _reconcile(self, leg, cid, px):
        """Explicit per-fill reconcile: venue (broker) view vs journal-derived state. Mismatch => G5 owner halt."""
        pos, jpos = self.state["position"], self.j.replay()["position"]
        if leg == "open":
            o = self.broker.query(cid)
            observed = {"broker_status": o and o["status"], "broker_price": o and o["price"],
                        "state_cid": pos and pos["cid"], "journal_cid": jpos and jpos["cid"]}
            ok = (o is not None and o["status"] == "FILLED" and abs(float(o["price"]) - float(px)) < 1e-9
                  and pos is not None and pos["cid"] == cid and jpos is not None and jpos["cid"] == cid)
        else:
            observed = {"state_position": pos, "journal_position": jpos}
            ok = pos is None and jpos is None
        res = "ok" if ok else "mismatch"
        self._ev("RECONCILE", {"leg": leg, "cid": cid, "expected_price": px, "observed": observed, "result": res},
                 event_id="recon:%s:%s" % (cid, leg))
        if not ok:
            self._halt("G5", "reconcile_mismatch", clearable="owner", halt_id="G5:recon:%s:%s" % (cid, leg))

    def _reconcile_unknown(self):
        for cid, i in list(self.state["intents"].items()):
            if i["status"] != "UNKNOWN" or self.state["run_status"] == "HALTED":
                continue
            r = None
            for _ in range(int(self.cfg["max_query_attempts"])):
                r = self.broker.query(cid)
                if r is not None:
                    break
            if r is not None and r["status"] == "FILLED":
                if self.state["position"] is None:
                    self._open_fill(cid, i["order"], r["price"])
                else:
                    self._halt("G5", "unknown_fill_with_open_position", clearable="owner", halt_id="G5:" + cid)
            elif r is not None:
                self._ev("INTENT", {"cid": cid, "status": r["status"], "order": i["order"]},
                         event_id="intent:%s:%s" % (cid, r["status"]))
            elif self.clock.now() - i["since"] > self.cfg["unknown_resolve_s"]:
                self._halt("G11", "unknown_order_unresolved", clearable="approval", halt_id="G11:" + cid)

    # ---------- approvals (R-3)
    def clear_halt(self, approval_id):
        """Clear ONE halt with an owner/risk approval record; writes APPROVAL into the hash chain."""
        try:
            with open(self.approvals_path, encoding="utf-8") as f:
                rec = json.load(f).get(approval_id) if approval_id else None
        except (OSError, ValueError):
            rec = None
        if not rec or not all(rec.get(k) for k in ("approver", "reason", "halt_id")):
            raise ApprovalRefused("no valid approval record for %r" % approval_id)
        if approval_id in self.state["approvals_used"]:
            raise ApprovalRefused("approval already used")
        h = self.state["halts"].get(rec["halt_id"])
        if not h or h["cleared"]:
            raise ApprovalRefused("halt %r not active" % rec["halt_id"])
        if h["clearable"] == "never":
            raise ApprovalRefused("halt is terminal")
        if h["clearable"] == "day_roll":
            raise ApprovalRefused("daily loss halt expires only at next UTC 00:00")
        if h["clearable"] == "owner" and rec["approver"] != "owner":
            raise ApprovalRefused("owner approval required")
        if rec["approver"] not in ("owner", "risk"):
            raise ApprovalRefused("approver not authorised")
        self._ev("APPROVAL", {"approval_id": approval_id, "approver": rec["approver"], "ts_utc": iso_utc(self.clock.now()),
                              "reason": rec["reason"], "halt_id": rec["halt_id"], "restore_risk": h["gate"] == "G6"},
                 event_id="approval:" + approval_id)
        return True

    # ---------- heartbeat / health file
    def _hb_tail(self):
        try:
            with open(self.hb_path, encoding="utf-8") as f:
                lines = [l for l in f if l.strip()]
            last = json.loads(lines[-1]); return last["seq"], None
        except (OSError, IndexError, ValueError):
            return 0, None

    def _heartbeat(self):
        now = self.clock.now()
        if self.last_hb is not None and now - self.last_hb < self.cfg["heartbeat_s"]:
            return
        self.hb_seq += 1; self.last_hb = now
        closed = self.closed_gates()
        hb = {"ts_utc": iso_utc(now), "ts_bkk": iso_utc(now + 7 * 3600).replace("Z", "+07:00"), "seq": self.hb_seq,
              "monitor": "DEGRADED" if self.health.degraded else ("RESYNCING" if self.health.state != OK else "RUNNING"),
              "health": self.health.state, "gates_open": not closed, "closed_gates": closed,
              "last_event_open_time": self.prev["open_time"] if self.prev else None,
              "lag_s": (now - self.health.last_event_t) if self.health.last_event_t is not None else None,
              "equity": self.equity(), "open_positions": 1 if self.state["position"] else 0,
              "halts": sorted(self.active_halts()), "label": LABEL, "run_status": self.state["run_status"],
              "min_equity": self.min_equity()[0], "min_equity_ts": self.min_equity()[1]}
        with open(self.hb_path, "a", encoding="utf-8") as f:
            f.write(canonical(hb) + "\n"); f.flush(); os.fsync(f.fileno())
        atomic_write(self.health_path, canonical(hb))
