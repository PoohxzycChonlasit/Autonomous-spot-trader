"""Append-only shadow session.

Observations are folded from the existing hash-chained journal. Strategy
numbers come from the sealed QR harness in SLICE mode. Infrastructure counts
are a separate report. This module does not open a market socket.
"""

import json
import os
from decimal import Decimal

from paperbot.runtime.journal import ChainJournal, canonical, sha
from research.qr004.synthetic_collector import (
    parse_quote,
    quote_defect,
    run_slice,
)

from .permits import resolve_permit


class ShadowStopped(RuntimeError):
    pass


class JournalHalt(RuntimeError):
    pass


def _durable_write(path, text):
    """Atomic replace. The engine helper also fsyncs the directory, which this Windows host refuses."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def _public(state):
    return {
        "source_id": state["source_id"],
        "stopped": state["stopped"],
        "start_clock_s": state["start_clock_s"],
        "observation_ids": list(state["observation_ids"]),
        "invalid_ids": list(state["invalid_ids"]),
        "duplicate_count": state["duplicate_count"],
        "gap_ids": list(state["gap_ids"]),
        "seals": {str(key): value for key, value in sorted(state["seals"].items())},
        "heartbeat_count": state["heartbeat_count"],
        "last_source_ts": state["last_source_ts"],
        "last_strategy_sha": state["last_strategy_sha"],
    }


def _empty(source_id):
    return {
        "source_id": source_id,
        "stopped": False,
        "start_clock_s": None,
        "observation_ids": [],
        "invalid_ids": [],
        "duplicate_count": 0,
        "gap_ids": [],
        "seals": {},
        "heartbeat_count": 0,
        "last_source_ts": None,
        "last_strategy_sha": None,
        "quotes": [],
        "rows_by_id": {},
    }


def _fold(source_id, rows):
    state = _empty(source_id)
    for _seq, event_id, _ts, kind, payload, _prev, _digest in rows:
        body = json.loads(payload)
        if kind == "SHADOW_START":
            state["start_clock_s"] = body["start_clock_s"]
            state["source_id"] = body["source_id"]
        elif kind == "OBSERVATION":
            state["observation_ids"].append(event_id)
            state["rows_by_id"][event_id] = body
            state["quotes"].append(body["quote"])
            state["last_source_ts"] = body["source_ts_ms"]
        elif kind == "INVALID":
            state["invalid_ids"].append(event_id)
            state["rows_by_id"][event_id] = body
        elif kind == "DUPLICATE":
            state["duplicate_count"] += 1
        elif kind == "GAP":
            state["gap_ids"].append(event_id)
        elif kind == "FEATURE_SEAL":
            state["seals"][int(body["te_ms"])] = int(body["seal_ts_ms"])
        elif kind == "HEARTBEAT":
            state["heartbeat_count"] += 1
        elif kind == "STRATEGY_REPORT":
            state["last_strategy_sha"] = body["report_sha256"]
        elif kind == "SHADOW_STOP":
            state["stopped"] = True
    return state


def _money(value):
    if value is None:
        return "UNKNOWN"
    return str(value)


def _drawdown(scored):
    if not scored:
        return "UNKNOWN"
    cumulative = Decimal("0")
    peak = Decimal("0")
    worst = Decimal("0")
    for item in scored:
        if item.P is None:
            return "UNKNOWN"
        cumulative += item.P
        if cumulative > peak:
            peak = cumulative
        drop = peak - cumulative
        if drop > worst:
            worst = drop
    return str(worst)


def strategy_view(result):
    """Hypothetical harness output. Infrastructure counters are not included."""
    scored = list(result.scored_strategy)
    fees = funding = net = None
    unknown = []
    if scored:
        fees = sum((item.fee or Decimal("0")) for item in scored)
        funding = sum((item.funding_pnl or Decimal("0")) for item in scored)
        net = sum((item.P or Decimal("0")) for item in scored)
        for item in scored:
            for name in ("fee", "funding_pnl", "P", "S", "q"):
                if getattr(item, name) is None:
                    unknown.append("%s:%s" % (item.te, name))
    else:
        unknown.append("scored_strategy")
    signals = [
        {"te": item.te, "side": item.side, "status": item.status}
        for item in result.attempts
        if item.path == "strategy" and item.side != 0
    ]
    skipped = [
        {"te": item.te, "status": item.status, "reason": item.reason}
        for item in result.attempts
        if item.path == "strategy" and (item.side == 0 or item.status == "NO_TRADE")
    ]
    considered = result.coverage_considered
    if considered:
        coverage = str(Decimal(result.coverage_unknown) / Decimal(considered))
    else:
        coverage = "UNKNOWN"
        unknown.append("coverage_ratio")
    report = {
        "role": result.role,
        "acceptance_label": result.acceptance_label,
        "alpha_evidence": False,
        "note": "shadow slice of the sealed harness; not alpha evidence",
        "signals": signals,
        "skipped": skipped,
        "hypothetical_fills": len(scored),
        "max_open": result.max_open,
        "fees": _money(fees),
        "funding": _money(funding),
        "net_pnl": _money(net),
        "drawdown": _drawdown(scored),
        "coverage_unknown": result.coverage_unknown,
        "coverage_considered": considered,
        "coverage_unknown_share": coverage,
        "omitted": list(result.omitted),
        "failure_blocked": result.failure_blocked,
        "unknown": unknown,
    }
    if result.alpha_evidence:
        raise RuntimeError("sealed harness returned alpha_evidence")
    report["report_sha256"] = sha(canonical(report))
    return report


class ShadowSession:
    def __init__(self, state_dir, clock, source_id, seal_root, max_source_gap_ms=60_000):
        self.permit = resolve_permit(source_id)
        if self.permit["live_socket"]:
            raise RuntimeError("permit marked a live socket")
        self.clock = clock
        self.seal_root = seal_root
        self.max_source_gap_ms = int(max_source_gap_ms)
        os.makedirs(state_dir, exist_ok=True)
        self.dir = state_dir
        self.status_path = os.path.join(state_dir, "shadow_status.json")
        self.hb_path = os.path.join(state_dir, "heartbeat.jsonl")
        self.j = ChainJournal(os.path.join(state_dir, "journal.sqlite"))
        ok, why = self.j.verify()
        if not ok:
            raise JournalHalt(why)
        self.state = _fold(source_id, self.j.rows())
        if self.state["start_clock_s"] is None:
            self._append("SHADOW_START", {
                "source_id": source_id,
                "permit_kind": self.permit["kind"],
                "start_clock_s": int(self.clock.now()),
                "live_ingestion": "DISABLED",
            }, event_id="shadow-start:%s" % source_id)
            self.state = _fold(source_id, self.j.rows())
        self._check_index()

    def _append(self, kind, payload, event_id=None):
        if event_id is None:
            event_id = sha(kind + "|" + canonical(payload))
        seq = self.j.append(int(self.clock.now()), kind, payload, event_id)
        return seq

    def _check_index(self):
        snap_path = self.j.snapshot_path
        if not os.path.exists(snap_path):
            self._write_index()
            return
        with open(snap_path, encoding="utf-8") as handle:
            snap = json.load(handle)
        seq, digest = self.j.tail()
        if snap.get("seq") != seq or snap.get("hash") != digest:
            raise JournalHalt("snapshot_seq_mismatch")
        if snap.get("shadow") != json.loads(canonical(_public(self.state))):
            raise JournalHalt("replay_ne_snapshot")

    def _write_index(self):
        seq, digest = self.j.tail()
        _durable_write(self.j.snapshot_path, canonical({
            "seq": seq,
            "hash": digest,
            "shadow": _public(self.state),
        }))

    def _touch(self):
        self.state = _fold(self.permit["source_id"], self.j.rows())
        self._write_index()

    def ingest(self, event):
        """Record one event. A repeated event_id does not append a second observation."""
        if self.state["stopped"]:
            raise ShadowStopped("shadow session is stopped")
        event_id = str(event["event_id"])
        source_ts = int(event["source_ts_ms"])
        receipt_ts = int(event["receipt_ts_ms"])
        seal_ts = event.get("seal_ts_ms")
        seal_value = None if seal_ts is None else int(seal_ts)
        if self.j.has(event_id):
            self._append("DUPLICATE", {"event_id": event_id}, event_id="dup:%s:%d" % (
                event_id, self.state["duplicate_count"] + 1))
            self._touch()
            return "duplicate"
        record = {
            "source_id": self.permit["source_id"],
            "provenance": self.permit["kind"],
            "source_ts_ms": source_ts,
            "receipt_ts_ms": receipt_ts,
            "seal_ts_ms": seal_value,
            "quote": event.get("quote"),
        }
        record["payload_sha256"] = sha(canonical(record))
        defect = ""
        quote = event.get("quote")
        try:
            parsed = parse_quote(quote)
            defect = quote_defect(parsed)
        except (TypeError, KeyError, ValueError) as exc:
            defect = "unparsed:%s" % type(exc).__name__
        if defect:
            record["defect"] = defect
            self._append("INVALID", record, event_id=event_id)
            self._touch()
            return "invalid"
        previous = self.state["last_source_ts"]
        if previous is not None and source_ts < previous:
            record["defect"] = "source_time_reversal"
            self._append("INVALID", record, event_id=event_id)
            self._touch()
            return "invalid"
        if previous is not None and source_ts - previous > self.max_source_gap_ms:
            self._append("GAP", {
                "from_source_ts_ms": previous,
                "to_source_ts_ms": source_ts,
            }, event_id="gap:%d:%d" % (previous, source_ts))
        self._append("OBSERVATION", record, event_id=event_id)
        self._touch()
        return "recorded"

    def feature_seal(self, te_ms, seal_ts_ms):
        if self.state["stopped"]:
            raise ShadowStopped("shadow session is stopped")
        self._append("FEATURE_SEAL", {
            "te_ms": int(te_ms),
            "seal_ts_ms": int(seal_ts_ms),
        }, event_id="seal:%d" % int(te_ms))
        self._touch()

    def infrastructure(self):
        now = int(self.clock.now())
        start = self.state["start_clock_s"]
        uptime = None if start is None else now - int(start)
        return {
            "live_ingestion": "DISABLED",
            "source_id": self.permit["source_id"],
            "permit_kind": self.permit["kind"],
            "running": not self.state["stopped"],
            "heartbeat_count": self.state["heartbeat_count"],
            "uptime_s": "UNKNOWN" if uptime is None else uptime,
            "observations": len(self.state["observation_ids"]),
            "invalid": len(self.state["invalid_ids"]),
            "duplicates": self.state["duplicate_count"],
            "gaps": len(self.state["gap_ids"]),
            "last_source_ts_ms": self.state["last_source_ts"],
        }

    def heartbeat(self):
        if self.state["stopped"]:
            raise ShadowStopped("shadow session is stopped")
        payload = self.infrastructure()
        payload["clock_s"] = int(self.clock.now())
        self._append("HEARTBEAT", payload, event_id="hb:%d:%d" % (
            payload["clock_s"], self.state["heartbeat_count"] + 1))
        self._touch()
        line = canonical(payload) + "\n"
        with open(self.hb_path, "a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
        _durable_write(self.status_path, canonical({
            "infrastructure": self.infrastructure(),
            "strategy_sha": self.state["last_strategy_sha"],
        }))
        return self.infrastructure()

    def evaluate(self, decision_times, window_start, window_end, funding_rows=(), predictions=(), disconnects=()):
        """Score recorded quotes with the sealed harness. Does not open a study."""
        if self.state["stopped"]:
            raise ShadowStopped("shadow session is stopped")
        result = run_slice(
            self.seal_root,
            self.state["quotes"],
            decision_times,
            funding_rows=funding_rows,
            predictions=predictions,
            disconnects=disconnects,
            seal_at=self.state["seals"],
            window_start=window_start,
            window_end=window_end,
        )
        strategy = strategy_view(result)
        health = self.infrastructure()
        self._append("STRATEGY_REPORT", strategy, event_id="strategy:%s" % strategy["report_sha256"])
        self._append("HEALTH_REPORT", health, event_id="health:%s:%d" % (
            sha(canonical(health)), self.state["heartbeat_count"]))
        self._touch()
        return {"strategy": strategy, "infrastructure": health}

    def stop(self):
        if self.state["stopped"]:
            return self.infrastructure()
        self.heartbeat()
        self._append("SHADOW_STOP", {"reason": "clean"}, event_id="shadow-stop")
        self._touch()
        _durable_write(self.status_path, canonical({
            "infrastructure": self.infrastructure(),
            "strategy_sha": self.state["last_strategy_sha"],
        }))
        return self.infrastructure()

    def close(self):
        self.j.db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def verify(self):
        ok, why = self.j.verify()
        if not ok:
            raise JournalHalt(why)
        self._check_index()
        return why
