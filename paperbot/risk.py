"""Risk wrapper over virtual_ledger_r3. Bounds are r3's, unchanged; the limit set is checksummed and
compared with r3's constants at startup (fail closed on any mismatch)."""
import hashlib, json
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


def limits_digest(limits):
    return hashlib.sha256(json.dumps(limits, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def r3_limits():
    return {"min_notional": str(R3.MIN_NOTIONAL_BAR), "max_notional_cap": str(R3.MAX_NOTIONAL_CAP),
            "min_stop_pct": str(R3.MIN_STOP_PCT), "max_stop_pct": str(R3.MAX_STOP_PCT),
            "max_open_positions": R3.MAX_OPEN_POSITIONS, "agg_risk_cap": str(R3.AGG_RISK_CAP),
            "max_loss_per_position": str(R3.MAX_RISK_PER_TRADE), "sizing_fees_rt": str(R3.SIZING_FEES_RT),
            "sizing_slippage": str(R3.SIZING_SLIPPAGE)}


def verify_risk_config(limits=None):
    limits = RISK_LIMITS if limits is None else limits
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
