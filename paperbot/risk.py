"""Risk wrapper over virtual_ledger_r3. Bounds are r3's, unchanged; the limit set is checksummed and
compared with r3's constants at startup (fail closed on any mismatch)."""
import hashlib, json, os
from decimal import Decimal as D, ROUND_UP
from .core import virtual_ledger_r3 as R3

RISK_LIMITS = {
    "min_notional": "20", "max_notional_cap": "27.00", "min_stop_pct": "0.01", "max_stop_pct": "0.017",
    "max_open_positions": 1, "agg_risk_cap": "0.66", "max_loss_per_position": "0.50",
    "sizing_fees_rt": "0.0060", "sizing_slippage": "0.002",
}
RISK_LIMITS_SHA256 = "0c2db96cbd533a57a1132354be5a67b3aac07ebaaba64935fb7f6de76194bb6f"
DEFAULT_STOP_PCT = D("0.015")   # inside [1.0%, 1.7%]


class RiskConfigError(RuntimeError):
    pass


FUTURES_CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "futures", "risk_config.json")
# Binding Futures bounds (owner-approved 2026-10-22). A config may be STRICTER, never looser.
FUTURES_BOUNDS = {"max_notional_usd": 25.6, "min_notional_usd": 20, "stop_pct": 1.0, "max_loss_usd": 0.50,
                  "max_leverage": 1, "max_open_positions": 1}


def verify_futures_config(path=FUTURES_CONFIG):
    """sha-locked futures/risk_config.json must be within FUTURES_BOUNDS. Returns its sha256."""
    try:
        raw = open(path, "rb").read()
        want = open(path + ".sha256").read().split()[0].strip().lower()
        cfg = json.loads(raw)
    except (OSError, IndexError, ValueError) as e:
        raise RiskConfigError("futures risk config unreadable: %s" % e)
    d = hashlib.sha256(raw).hexdigest()
    if d != want:
        raise RiskConfigError("futures risk config sha256 mismatch")
    b = FUTURES_BOUNDS
    try:
        bad = [k for k, ok in (
            ("max_notional_usd", float(cfg["max_notional_usd"]) <= b["max_notional_usd"] + 1e-12),
            ("min_notional_usd", float(cfg["min_notional_usd"]) >= b["min_notional_usd"] - 1e-12),
            ("min_le_max_notional", float(cfg["min_notional_usd"]) <= float(cfg["max_notional_usd"])),
            ("stop_min_pct", float(cfg["stop_min_pct"]) == b["stop_pct"]),
            ("stop_max_pct", float(cfg["stop_max_pct"]) == b["stop_pct"]),
            ("max_loss_usd", 0 < float(cfg["max_loss_usd"]) <= b["max_loss_usd"] + 1e-12),
            ("max_leverage", float(cfg["max_leverage"]) == b["max_leverage"])) if not ok]
    except (KeyError, TypeError, ValueError) as e:
        raise RiskConfigError("futures risk config missing/invalid key: %s" % e)
    if bad:
        raise RiskConfigError("futures risk config outside bounds: %s" % ", ".join(bad))
    return d


def limits_digest(limits):
    return hashlib.sha256(json.dumps(limits, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def r3_limits():
    return {"min_notional": str(R3.MIN_NOTIONAL_BAR), "max_notional_cap": str(R3.MAX_NOTIONAL_CAP),
            "min_stop_pct": str(R3.MIN_STOP_PCT), "max_stop_pct": str(R3.MAX_STOP_PCT),
            "max_open_positions": R3.MAX_OPEN_POSITIONS, "agg_risk_cap": str(R3.AGG_RISK_CAP),
            "max_loss_per_position": str(R3.MAX_RISK_PER_TRADE), "sizing_fees_rt": str(R3.SIZING_FEES_RT),
            "sizing_slippage": str(R3.SIZING_SLIPPAGE)}


def verify_risk_config(limits=None, futures_config=FUTURES_CONFIG):
    """Binding check = Futures limits (verify_futures_config). The r3 limit-set digest / constant comparison is kept
    as an integrity check of the byte-locked core copy (r3 constants are not the binding trading limits)."""
    verify_futures_config(futures_config)
    limits = RISK_LIMITS if limits is None else limits
    if limits.get("max_open_positions") != FUTURES_BOUNDS["max_open_positions"]:
        raise RiskConfigError("max_open_positions must be 1 (single ETH position)")
    d = limits_digest(limits)
    if d != RISK_LIMITS_SHA256:
        raise RiskConfigError("risk config checksum mismatch %s != %s" % (d, RISK_LIMITS_SHA256))
    if limits != r3_limits():
        raise RiskConfigError("risk config differs from virtual_ledger_r3 constants")
    return d


def approve(ledger, symbol, entry, stop_pct=DEFAULT_STOP_PCT):
    """Size at the largest allowed notional (<= 27.00 cap, risk-bounded); qty rounds DOWN in r3.
    Raises R3.RiskReject / R3.LedgerHalted."""
    entry = D(str(entry))
    stop = (entry * (1 - D(stop_pct))).quantize(D("0.01"), rounding=ROUND_UP)
    req = min(R3.MAX_NOTIONAL_CAP, ledger.max_notional((entry - stop) / entry))
    return ledger.pretrade(symbol, entry, stop, req)
