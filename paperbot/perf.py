"""Performance log readout and pre-registered baselines (cash, buy-and-hold, seeded random entry).
Everything here is labelled ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE. With the NOT_A_STRATEGY signal the
numbers only check the machinery; they are not performance and must not be presented as such."""
import hashlib, json, random
from decimal import Decimal as D
from .core.virtual_ledger_r3 import FEES_RT_DEFAULT, SLIPPAGE
from .risk import DEFAULT_STOP_PCT
from .sim_broker import fill_price

LABEL = "ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE"
NOTIONAL = D("21.70")


def report(journal):
    kinds = dict(journal.q("SELECT kind, COUNT(*) FROM decisions GROUP BY kind"))
    eq = [D(r[0]) for r in journal.q("SELECT equity FROM perf ORDER BY bar_ts")]
    peak, mdd = None, D(0)
    for e in eq:
        peak = e if peak is None or e > peak else peak
        mdd = max(mdd, peak - e)
    return {"label": LABEL, "signal_label": "NOT_A_STRATEGY", "decision_counts": kinds,
            "fills": journal.q("SELECT COUNT(*) FROM fills")[0][0],
            "anomalies": journal.q("SELECT COUNT(*) FROM anomalies")[0][0],
            "halts": [r[0] for r in journal.q("SELECT reason FROM halts ORDER BY seq")],
            "bars_logged": len(eq), "max_equity_drawdown_engineering": str(mdd),
            "note": "engineering test of the pipeline; no strategy performance is claimed"}


def simulate(bars, entries, hold, stop_pct=DEFAULT_STOP_PCT, notional=NOTIONAL, fees_rt=FEES_RT_DEFAULT, slip=SLIPPAGE):
    """Same timing/cost model as the engine: entry at open of i+1 (+slip), intrabar stop at
    min(open, stop) (-slip), else exit at open of entry+hold+1 (-slip); fees_rt/2 per side.
    Returns list of net PnL per trade (Decimal). Non-overlapping."""
    out, busy_until = [], -1
    n = len(bars)
    for i in sorted(entries):
        e = i + 1
        if i <= busy_until or e >= n:
            continue
        px = fill_price("BUY", bars[e].open, slip)
        qty = notional / px
        stop = px * (1 - stop_pct)
        exit_px, j = None, e
        while j < n:
            if bars[j].low <= stop:
                exit_px = fill_price("SELL", min(bars[j].open, stop), slip); break
            if j == e + hold and j + 1 < n:
                exit_px = fill_price("SELL", bars[j + 1].open, slip); j += 1; break
            j += 1
        if exit_px is None:
            break
        out.append((exit_px - px) * qty - (px + exit_px) * qty * fees_rt / 2)
        busy_until = j
    return out


def net_per_trade(pnls):
    return (sum(pnls, D(0)) / len(pnls)) if pnls else D(0)


def percentile_rank(value, dist):
    return 100.0 * sum(1 for x in dist if x <= value) / len(dist)


def write_prereg(path, params):
    """Written BEFORE any baseline is computed; returns its sha256."""
    blob = json.dumps(params, sort_keys=True, indent=1).encode()
    with open(path, "wb") as f:
        f.write(blob)
    return hashlib.sha256(blob).hexdigest()


def run_baselines(bars, prereg_path, seeds=range(1000), n_entries=40, hold=5, period=7, phase=3):
    params = {"label": LABEL, "metric": "net PnL per trade after fees and slippage (USDT)",
              "seeds": [min(seeds), max(seeds), len(seeds)], "n_entries": n_entries, "hold": hold,
              "notional": str(NOTIONAL), "stop_pct": str(DEFAULT_STOP_PCT), "fees_rt": str(FEES_RT_DEFAULT),
              "slippage": str(SLIPPAGE), "n_bars": len(bars), "first_ts": bars[0].ts, "last_ts": bars[-1].ts,
              "test_signal": {"period": period, "phase": phase}}
    sha = write_prereg(prereg_path, params)
    with open(prereg_path, "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == sha
    # buy-and-hold: one trade, same costs
    b = fill_price("BUY", bars[0].open); s = fill_price("SELL", bars[-1].close); q = NOTIONAL / b
    bh = (s - b) * q - (b + s) * q * FEES_RT_DEFAULT / 2
    dist = []
    for sd in seeds:
        rng = random.Random(sd)
        dist.append(net_per_trade(simulate(bars, rng.sample(range(len(bars) - 1), n_entries), hold)))
    sig = net_per_trade(simulate(bars, [i for i in range(len(bars)) if i % period == phase], hold))
    srt = sorted(dist)
    return {"label": LABEL, "prereg_sha256": sha, "cash": "0", "buy_and_hold_net": str(bh),
            "random_entry": {"seeds": len(dist), "p05": str(srt[len(srt) // 20]), "p50": str(srt[len(srt) // 2]),
                             "p95": str(srt[(len(srt) * 19) // 20])},
            "not_a_strategy_net_per_trade": str(sig),
            "not_a_strategy_percentile_in_random": percentile_rank(sig, dist),
            "note": "machinery check only; NOT_A_STRATEGY is not a strategy and this is not performance"}
