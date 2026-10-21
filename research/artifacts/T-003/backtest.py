#!/usr/bin/env python3
"""RESEARCH_ONLY / NOT_EXECUTABLE_AT_$30
H1 Donchian-20 breakout — FROZEN params, no tuning.
"""
from __future__ import annotations
import json, csv, os, math
import numpy as np
import datetime as dt
from pathlib import Path

H = Path("/workspace/h1")
A = Path("/workspace/autonomous-ai-trading-team/artifacts/T-003")
A.mkdir(parents=True, exist_ok=True)

LABEL = "RESEARCH_ONLY / NOT_EXECUTABLE_AT_$30"
PARAMS = {
    "strategy": "H1",
    "lookback": 20,
    "atr_period": 14,
    "stop_atr_mult": 2.0,
    "taker_fee_per_side": 0.00045,
    "slippage_per_side": 0.00025,
    "round_trip_cost": 0.0014,
    "stop_exit_slip_mult_sensitivity": 2.0,
    "IS": ["2023-01-01", "2024-12-31"],
    "OOS": ["2025-01-01", "2026-09-30"],
    "wf_block_months": 6,
    "bootstrap_block_trades": 10,
    "bootstrap_resamples": 5000,
    "random_sims": 1000,
    "seed": 12345,
    "label": LABEL,
}


def ms_utc(s: str) -> int:
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def iso(ms: int) -> str:
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# --- load klines ---
K = json.loads((H / "klines.json").read_text())
t = np.array([k[0] for k in K], dtype=np.int64)
o = np.array([float(k[1]) for k in K])
h = np.array([float(k[2]) for k in K])
l = np.array([float(k[3]) for k in K])
c = np.array([float(k[4]) for k in K])
n = len(t)
assert n == 32857

# --- funding (hourly) ---
funding_status = "MISSING"
fund_by_hour: dict[int, float] = {}
try:
    F = json.loads((H / "hl_funding.json").read_text())
    for f in F:
        hr = (int(f["time"]) // 3_600_000) * 3_600_000
        fund_by_hour[hr] = float(f["fundingRate"])
    if fund_by_hour:
        funding_status = (
            f"AVAILABLE {iso(min(fund_by_hour))} .. {iso(max(fund_by_hour))} "
            f"({len(fund_by_hour)} hourly pts). Hours without HL data treated as 0 funding. "
            f"HL BTC funding history begins ~2023-05-12 (no earlier pts)."
        )
except Exception as e:
    funding_status = f"MISSING ({e})"

fr = np.array([fund_by_hour.get(int(x), 0.0) for x in t], dtype=float)

# --- ATR Wilder on completed bars ---
prev_c = np.roll(c, 1)
prev_c[0] = c[0]
tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
atr = np.full(n, np.nan)
ap = PARAMS["atr_period"]
atr[ap - 1] = tr[:ap].mean()
for i in range(ap, n):
    atr[i] = (atr[i - 1] * (ap - 1) + tr[i]) / ap

# --- signals on bar close (completed bars i-L .. i-1) ---
L = PARAMS["lookback"]
sig = np.zeros(n, dtype=np.int8)
for i in range(L, n):
    if c[i] > h[i - L : i].max():
        sig[i] = 1
    elif c[i] < l[i - L : i].min():
        sig[i] = -1


def simulate(
    mode: str = "h1",
    stop_slip_mult: float = 1.0,
    rand_signals: dict[int, int] | None = None,
    rand_hold_hours: dict[int, int] | None = None,
    bar_lo: int = 0,
    bar_hi: int | None = None,
) -> list[dict]:
    """
    mode='h1': use Donchian signals; exit on opposite signal (reverse at next open) or stop.
    mode='random': entries at rand_signals keys (signal bar); exit on stop or after hold hours.
    Position entered at next bar open after signal. One position at a time.
    Funding: for each hour bar k while holding (from open of entry bar through exit bar exclusive? 
    HL funding is continuous hourly. We charge funding for each completed hour bar index held
    from entry_bar inclusive through exit_bar exclusive (hours fully held).
    Long pays fundingRate (negative rate = receive); short receives fundingRate.
    net funding pnl = -dir * sum(rates) for hours held.
    """
    hi = n - 1 if bar_hi is None else bar_hi
    trades: list[dict] = []
    i = max(L, bar_lo)
    while i < hi:
        if mode == "h1":
            s = int(sig[i])
        else:
            s = int(rand_signals.get(i, 0)) if rand_signals else 0
        if s == 0:
            i += 1
            continue
        # enter at next open
        j = i + 1
        if j > hi:
            break
        d = s
        ep = float(o[j])
        a = float(atr[i])  # ATR from completed bars at signal/entry decision
        if not math.isfinite(a) or a <= 0:
            i += 1
            continue
        stop = ep - d * PARAMS["stop_atr_mult"] * a
        hold_limit = None
        if mode == "random" and rand_hold_hours is not None:
            hold_limit = int(rand_hold_hours.get(i, 10**9))

        fsum = 0.0
        k = j
        reason = "eod"
        xp = float(c[min(hi, n - 1)])
        xi = min(hi, n - 1)

        while k <= hi:
            # funding for hour starting at t[k] while position open at start of hour
            fsum += -d * float(fr[k])

            # stop check on bar k
            if d == 1:
                gapped = o[k] <= stop
                hit = l[k] <= stop
            else:
                gapped = o[k] >= stop
                hit = h[k] >= stop
            if hit:
                xp = float(o[k]) if gapped else float(stop)
                xi = k
                reason = "stop"
                break

            # opposite signal (H1) on close of k -> reverse at next open
            if mode == "h1" and k > j and sig[k] == -d and k + 1 <= hi:
                xi = k + 1
                xp = float(o[xi])
                reason = "reverse"
                # funding for exit bar hour: we exit at open, so do not charge fr[xi]
                # we already charged fr[k] (signal bar fully held) — correct
                break

            # random time exit
            if hold_limit is not None and (k - j) >= hold_limit:
                if k + 1 <= hi:
                    xi = k + 1
                    xp = float(o[xi])
                    reason = "time"
                else:
                    xi = k
                    xp = float(c[k])
                    reason = "eod"
                break

            k += 1
            if k > hi:
                xi = hi
                xp = float(c[hi])
                reason = "eod"
                break

        # If we exited by reverse/time at open of xi, we charged funding through signal/hold bar
        # but also charged on the loop when k reached exit path... already handled.
        # If stop on entry bar itself (k==j), funding for that hour still charged once — OK.

        # Remove funding on exit bar if exit at open of xi via reverse/time (position not held that hour)
        if reason in ("reverse", "time") and xi > j:
            # funding was charged for bars j..signal_bar inclusive in the loop;
            # for reverse, loop broke at k=signal, charged fr[k], then set xi=k+1 — good.
            # for time same.
            pass

        gross = d * (xp - ep) / ep
        entry_slip = PARAMS["slippage_per_side"]
        exit_slip = PARAMS["slippage_per_side"] * (stop_slip_mult if reason == "stop" else 1.0)
        cost = 2 * PARAMS["taker_fee_per_side"] + entry_slip + exit_slip
        net = gross - cost + fsum
        trades.append(
            {
                "entry_time": int(t[j]),
                "exit_time": int(t[xi]),
                "entry_bar": int(j),
                "exit_bar": int(xi),
                "dir": int(d),
                "entry_px": ep,
                "exit_px": xp,
                "stop_px": float(stop),
                "atr_at_entry": a,
                "reason": reason,
                "gross": gross,
                "cost": cost,
                "funding": fsum,
                "net": net,
                "hold_hours": int(xi - j),
            }
        )
        if reason == "reverse":
            # opposite signal at xi-1; re-process that bar as new entry signal
            i = xi - 1
            continue
        if reason == "stop":
            i = xi  # signal on close of the stop bar may open a new trade at next open
            continue
        if reason == "time":
            i = xi  # scan from exit bar onward for new random signals
            continue
        # eod
        break
    return trades


def filter_by_entry(trades, a, b):
    lo, hi = ms_utc(a), ms_utc(b) + 86_400_000  # inclusive end date
    return [x for x in trades if lo <= x["entry_time"] < hi]


def trade_stats(trades):
    if not trades:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "win_rate": None,
            "total": 0.0,
            "max_dd_additive": 0.0,
            "mean_gross": None,
            "total_funding": 0.0,
        }
    r = np.array([x["net"] for x in trades], float)
    eq = np.cumsum(r)
    peak = np.maximum.accumulate(np.concatenate([[0.0], eq]))
    dd = float((peak[1:] - eq).max()) if len(eq) else 0.0
    return {
        "n": int(len(r)),
        "mean": float(r.mean()),
        "median": float(np.median(r)),
        "win_rate": float((r > 0).mean()),
        "total": float(r.sum()),
        "max_dd_additive": dd,
        "mean_gross": float(np.mean([x["gross"] for x in trades])),
        "total_funding": float(sum(x["funding"] for x in trades)),
    }


def block_bootstrap_ci(returns, block=10, n_boot=5000, seed=12345):
    r = np.asarray(returns, float)
    m = len(r)
    if m == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot)
    for b in range(n_boot):
        idx = []
        while len(idx) < m:
            s = int(rng.integers(0, m))
            ln = int(rng.geometric(1.0 / block))
            for q in range(ln):
                idx.append((s + q) % m)
                if len(idx) >= m:
                    break
        means[b] = r[np.array(idx[:m])].mean()
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


# --- main H1 run ---
print("Running H1...", flush=True)
ALL = simulate("h1", stop_slip_mult=1.0)
ALL_sens = simulate("h1", stop_slip_mult=PARAMS["stop_exit_slip_mult_sensitivity"])

IS = filter_by_entry(ALL, *PARAMS["IS"])
OOS = filter_by_entry(ALL, *PARAMS["OOS"])
OOS_sens = filter_by_entry(ALL_sens, *PARAMS["OOS"])

IS_s = trade_stats(IS)
OOS_s = trade_stats(OOS)
OOS_sens_s = trade_stats(OOS_sens)
ci = block_bootstrap_ci([x["net"] for x in OOS], PARAMS["bootstrap_block_trades"], PARAMS["bootstrap_resamples"], PARAMS["seed"])

# walk-forward 6-month blocks spanning full sample, reported per block
wf = []
y, m = 2023, 1
while (y, m) <= (2026, 4):
    a = f"{y}-{m:02d}-01"
    m2 = m + 6
    y2 = y + (m2 - 1) // 12
    m2 = (m2 - 1) % 12 + 1
    end_d = dt.date(y2, m2, 1) - dt.timedelta(days=1)
    b = min(end_d.isoformat(), "2026-09-30")
    blk = filter_by_entry(ALL, a, b)
    wf.append({"block": f"{a}..{b}", **trade_stats(blk)})
    y, m = y2, m2

# buy-and-hold OOS
oi = np.where((t >= ms_utc(PARAMS["OOS"][0])) & (t < ms_utc(PARAMS["OOS"][1]) + 86_400_000))[0]
i0, i1 = int(oi[0]), int(oi[-1])
bh_gross = float(c[i1] / o[i0] - 1)
bh_cost = 2 * (PARAMS["taker_fee_per_side"] + PARAMS["slippage_per_side"])
bh_fund = float(-fr[i0 : i1 + 1].sum())  # long pays
baselines = {
    "buy_and_hold_OOS": {
        "entry_time": iso(int(t[i0])),
        "exit_time": iso(int(t[i1])),
        "entry_px": float(o[i0]),
        "exit_px": float(c[i1]),
        "gross": bh_gross,
        "net_after_rt_cost": bh_gross - bh_cost,
        "net_after_rt_cost_and_funding": bh_gross - bh_cost + bh_fund,
        "funding_long": bh_fund,
    }
}

# random-entry baseline
print(f"Random sims ({PARAMS['random_sims']})...", flush=True)
rng = np.random.default_rng(PARAMS["seed"])
oos_holds = [max(1, x["hold_hours"]) for x in OOS] or [10]
NT = len(OOS)
# eligible signal bars: need next bar in OOS window
elig = np.arange(max(L, i0 - 1), i1)  # signal can be prior bar to entry in OOS
rand_means = []
for s_ in range(PARAMS["random_sims"]):
    if NT == 0:
        rand_means.append(0.0)
        continue
    # non-overlapping: pick NT signal bars with greedy spacing using sampled holds
    chosen = []
    pool = elig.copy()
    rng.shuffle(pool)
    occupied_until = -1
    for b in pool:
        if b <= occupied_until:
            continue
        chosen.append(int(b))
        # occupy through approximate hold
        occupied_until = b + 1 + int(rng.choice(oos_holds))
        if len(chosen) >= NT:
            break
    # if not enough non-overlapping, pad with remaining
    if len(chosen) < NT:
        rest = [int(b) for b in pool if int(b) not in set(chosen)]
        chosen += rest[: NT - len(chosen)]
    chosen = sorted(chosen[:NT])
    rs = {b: int(rng.choice([-1, 1])) for b in chosen}
    rh = {b: int(rng.choice(oos_holds)) for b in chosen}
    T = simulate("random", stop_slip_mult=1.0, rand_signals=rs, rand_hold_hours=rh, bar_lo=0, bar_hi=i1)
    # keep trades with entry in OOS
    T = filter_by_entry(T, *PARAMS["OOS"])
    # if more/fewer than NT due to collisions, take first NT or all
    if not T:
        rand_means.append(0.0)
    else:
        rand_means.append(float(np.mean([x["net"] for x in T[:NT]])))

rm = np.array(rand_means)
h1_mean = OOS_s["mean"] if OOS_s["mean"] is not None else 0.0
pct = float((rm < h1_mean).mean() * 100) if NT else 0.0
baselines["random_entries"] = {
    "n_sims": PARAMS["random_sims"],
    "target_trades": NT,
    "mean_of_means": float(rm.mean()),
    "p5": float(np.percentile(rm, 5)),
    "p50": float(np.percentile(rm, 50)),
    "p95": float(np.percentile(rm, 95)),
    "H1_OOS_mean": h1_mean,
    "H1_percentile_vs_random": pct,
    "beats_random_95th": bool(h1_mean > float(np.percentile(rm, 95))),
    "note": (
        "Same trade count (non-overlapping greedy), random direction & timing in OOS window, "
        "same 2xATR stop & costs/funding; non-stop exit after hold hours resampled from H1 OOS holds "
        "(proxy for opposite-signal exit duration)."
    ),
}

# optional HL candle divergence
hl_div = "not measured (HL candleSnapshot not fetched)"
try:
    import urllib.request

    # sample a few overlapping windows
    diffs = []
    for start_ms in [ms_utc("2025-01-01"), ms_utc("2025-06-01"), ms_utc("2026-01-01")]:
        body = json.dumps(
            {"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1h", "startTime": start_ms, "endTime": start_ms + 7 * 86400000}}
        ).encode()
        req = urllib.request.Request(
            "https://api.hyperliquid.xyz/info",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        candles = json.load(urllib.request.urlopen(req, timeout=10))
        by_t = {int(x["t"]): float(x["c"]) for x in candles}
        for ti, cc in zip(t, c):
            if ti in by_t:
                diffs.append(abs(by_t[ti] - cc) / cc * 10000)
        if len(diffs) > 500:
            break
    if diffs:
        hl_div = {
            "n_overlap_hours": len(diffs),
            "mean_abs_close_diff_bps": float(np.mean(diffs)),
            "median_abs_close_diff_bps": float(np.median(diffs)),
            "note": "Binance USDT-M BTCUSDT vs HL BTC 1h close; sample windows only",
        }
except Exception as e:
    hl_div = f"not measured ({e})"

# verdict
if OOS_s["n"] < 100:
    verdict = "UNKNOWN"
elif OOS_s["mean"] is None or OOS_s["mean"] <= 0 or (ci[0] is not None and ci[0] <= 0) or pct < 95:
    verdict = "REJECT"
else:
    verdict = "CANDIDATE"

results = {
    "label": LABEL,
    "params": PARAMS,
    "data": {
        "klines": "Binance USDT-M BTCUSDT 1H",
        "n_bars": n,
        "first": iso(int(t[0])),
        "last": iso(int(t[-1])),
        "funding": funding_status,
        "hl_vs_binance_close": hl_div,
    },
    "IS": IS_s,
    "OOS": OOS_s,
    "OOS_stop_slip_2x": OOS_sens_s,
    "OOS_mean_CI95_block_bootstrap": {"block_trades": 10, "resamples": 5000, "ci95": ci},
    "walk_forward_6m": wf,
    "baselines": baselines,
    "verdict": verdict,
    "verdict_rule": "REJECT if OOS mean net<=0 or CI lower<=0 or not beating random at 95th pct; UNKNOWN if OOS trades<100; else CANDIDATE",
}

# --- write artifacts ---
(A / "results.json").write_text(json.dumps(results, indent=2, default=float))
(H / "results.json").write_text(json.dumps(results, indent=2, default=float))
(H / "params.json").write_text(json.dumps(PARAMS, indent=2))
(H / "variants_tried.json").write_text(
    json.dumps(
        [{"id": "H1-frozen", "params": PARAMS, "note": "only config run; FROZEN no tuning"}],
        indent=2,
    )
)
(H / "baselines.json").write_text(json.dumps(baselines, indent=2, default=float))

fields = list(OOS[0].keys()) if OOS else [
    "entry_time", "exit_time", "entry_bar", "exit_bar", "dir", "entry_px", "exit_px",
    "stop_px", "atr_at_entry", "reason", "gross", "cost", "funding", "net", "hold_hours",
]
with open(H / "oos_trades.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for x in OOS:
        w.writerow(x)

# report.md
def pct_s(x):
    return "n/a" if x is None else f"{100*x:.4f}%"

lines = [
    f"# H1 Backtest Report — {LABEL}",
    "",
    "## Verdict",
    f"**{verdict}**",
    "",
    f"Rule: {results['verdict_rule']}",
    "",
    "## Data",
    f"- Klines: Binance USDT-M BTCUSDT 1H, {n} bars, {iso(int(t[0]))} .. {iso(int(t[-1]))}",
    f"- Funding: {funding_status}",
    f"- HL vs Binance close: {json.dumps(hl_div) if isinstance(hl_div, dict) else hl_div}",
    "",
    "## Frozen params",
    "```json",
    json.dumps(PARAMS, indent=2),
    "```",
    "",
    "## In-sample (2023-01-01..2024-12-31)",
    f"- trades={IS_s['n']} mean={pct_s(IS_s['mean'])} median={pct_s(IS_s['median'])} "
    f"win={pct_s(IS_s['win_rate'])} total={pct_s(IS_s['total'])} maxDD_add={pct_s(IS_s['max_dd_additive'])} "
    f"funding_sum={pct_s(IS_s['total_funding'])}",
    "",
    "## Out-of-sample (2025-01-01..2026-09-30)",
    f"- trades={OOS_s['n']} mean={pct_s(OOS_s['mean'])} median={pct_s(OOS_s['median'])} "
    f"win={pct_s(OOS_s['win_rate'])} total={pct_s(OOS_s['total'])} maxDD_add={pct_s(OOS_s['max_dd_additive'])} "
    f"funding_sum={pct_s(OOS_s['total_funding'])}",
    f"- 95% CI (block bootstrap, block~10, 5000): [{pct_s(ci[0])}, {pct_s(ci[1])}]",
    f"- Sensitivity 2x stop slippage: mean={pct_s(OOS_sens_s['mean'])} total={pct_s(OOS_sens_s['total'])} n={OOS_sens_s['n']}",
    "",
    "## Walk-forward 6m blocks",
]
for b in wf:
    lines.append(
        f"- {b['block']}: n={b['n']} mean={pct_s(b['mean'])} total={pct_s(b['total'])} "
        f"win={pct_s(b['win_rate'])} maxDD={pct_s(b['max_dd_additive'])}"
    )
lines += [
    "",
    "## Baselines",
    f"- Buy&hold OOS gross={pct_s(bh_gross)} net_cost={pct_s(bh_gross-bh_cost)} "
    f"net_cost_fund={pct_s(bh_gross-bh_cost+bh_fund)}",
    f"- Random entries: H1 percentile={pct:.1f}th; random mean_of_means={pct_s(float(rm.mean()))}; "
    f"p95={pct_s(float(np.percentile(rm,95)))}; beats_95th={baselines['random_entries']['beats_random_95th']}",
    "",
    "## Files",
    "- `/workspace/autonomous-ai-trading-team/artifacts/T-003/results.json`",
    "- `/workspace/autonomous-ai-trading-team/artifacts/T-003/report.md`",
    "- `/workspace/autonomous-ai-trading-team/artifacts/T-003/backtest.py`",
    "- `/workspace/h1/params.json`, `variants_tried.json`, `oos_trades.csv`, `baselines.json`",
    "",
    f"Generated: {dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime('%Y-%m-%d %H:%M:%S ICT')}",
]
(A / "report.md").write_text("\n".join(lines))
(H / "report.md").write_text("\n".join(lines))

print(json.dumps({"verdict": verdict, "IS": IS_s, "OOS": OOS_s, "CI": ci, "pct": pct, "bh": baselines["buy_and_hold_OOS"], "funding": funding_status, "hl_div": hl_div}, indent=2, default=float))
for b in wf:
    print(b["block"], b["n"], pct_s(b["mean"]), pct_s(b["total"]))
