#!/usr/bin/env python3
"""H2-MR4H RESEARCH_ONLY backtest. Params read from params.json (frozen, not modified)."""
import json, csv, sys, math, random
from datetime import datetime, timezone
import numpy as np

D = "/workspace/h2-mr4h"
P = json.load(open(f"{D}/params.json"))
pf = P["parameters_frozen"]; rs = P["risk_shape"]; cm = P["costs_model"]
SMA_N, ATR_N = pf["sma_n"], pf["atr_n"]
EM, TPM, SLM, TS = pf["entry_atr_mult"], pf["tp_atr_mult"], pf["stop_atr_mult"], pf["time_stop_bars"]
RISK, NMIN, NMAX = rs["max_risk_per_trade_usd"], 5.0, 100.0
EQ0, HALT = rs["simulated_equity_usd"], rs["drawdown_halt_usd"]
FEE, SLIP = cm["taker_fee_per_side"], cm["slippage_per_side"]
SEED = 20261014
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.append(s)

K = json.load(open(f"{D}/klines.json"))
t = np.array([k[0] for k in K], dtype=np.int64)
o = np.array([float(k[1]) for k in K]); h = np.array([float(k[2]) for k in K])
l = np.array([float(k[3]) for k in K]); c = np.array([float(k[4]) for k in K])
N = len(t)
gaps = int(np.sum(np.diff(t) != 4*3600*1000))
log(f"bars={N} first={datetime.fromtimestamp(t[0]/1000,timezone.utc)} last={datetime.fromtimestamp(t[-1]/1000,timezone.utc)} non4h_gaps={gaps}")

# Indicators on completed bars (value at i uses bars <= i). ATR = Wilder RMA of True Range.
sma = np.full(N, np.nan)
cs = np.cumsum(c)
for i in range(SMA_N-1, N):
    sma[i] = (cs[i] - (cs[i-SMA_N] if i >= SMA_N else 0)) / SMA_N
tr = np.empty(N); tr[0] = h[0]-l[0]
tr[1:] = np.maximum(h[1:]-l[1:], np.maximum(abs(h[1:]-c[:-1]), abs(l[1:]-c[:-1])))
atr = np.full(N, np.nan); atr[ATR_N-1] = tr[:ATR_N].mean()
for i in range(ATR_N, N): atr[i] = (atr[i-1]*(ATR_N-1) + tr[i]) / ATR_N
sig = (~np.isnan(sma)) & (~np.isnan(atr)) & (c < sma - EM*atr)

def ts(i): return datetime.fromtimestamp(t[i]/1000, timezone.utc)
def ms(y,m,d): return int(datetime(y,m,d,tzinfo=timezone.utc).timestamp()*1000)
IS = (ms(2023,1,1), ms(2025,1,1)); OOS = (ms(2025,1,1), ms(2026,10,1))

def run_trade(e, a, fee=FEE, slip=SLIP, stop_slip_mult=1.0):
    """e = entry bar index (fill at o[e]); a = ATR at signal bar e-1. Returns dict or None if not enough data."""
    entry = o[e]; tp = entry + TPM*a; st = entry - SLM*a
    xi, xp, why = None, None, None
    for j in range(e, min(e+TS, N)):
        if j > e and o[j] <= st: xi, xp, why = j, o[j], "stop_gap"; break
        hit_s = l[j] <= st; hit_t = h[j] >= tp
        if hit_s: xi, xp, why = j, st, ("stop_both" if hit_t else "stop"); break   # worst case
        if hit_t: xi, xp, why = j, tp, "tp"; break
    if xi is None:
        if e+TS >= N: return None
        xi, xp, why = e+TS, o[e+TS], "time"
    xs = slip*(stop_slip_mult if why.startswith("stop") else 1.0)
    gross = xp/entry - 1
    net = (xp*(1-xs))/(entry*(1+slip)) - 1 - 2*fee
    sdf = (entry-st)/entry
    notional = min(max(RISK/sdf, NMIN), NMAX)
    return dict(entry_i=e, exit_i=xi, entry_time=ts(e).isoformat(), exit_time=ts(xi).isoformat(),
                entry=entry, tp=tp, stop=st, exit=xp, reason=why, bars_held=xi-e,
                gross_ret=gross, net_ret=net, stop_dist_frac=sdf, notional=notional,
                dollar_risk=notional*sdf, pnl_usd=notional*net)

def backtest(**kw):
    trades = []; i = 0
    while i < N-1:
        if sig[i]:
            tr_ = run_trade(i+1, atr[i], **kw)
            if tr_ is None: break
            trades.append(tr_); i = tr_["exit_i"]   # signals allowed from exit bar's close onward
            if tr_["reason"] == "time": i = tr_["exit_i"] - 0  # exited at open of exit bar; its close may signal
            continue
        i += 1
    return trades

def split(tr, rng): return [x for x in tr if rng[0] <= t[x["entry_i"]] < rng[1]]

def stats(tr):
    r = np.array([x["net_ret"] for x in tr])
    if len(r) == 0: return dict(n=0)
    eq = np.cumsum(r); dd = float(np.max(np.maximum.accumulate(np.concatenate([[0],eq])) - np.concatenate([[0],eq])))
    return dict(n=len(r), mean=float(r.mean()), median=float(np.median(r)), win_pct=float((r>0).mean()*100),
                total_sum=float(r.sum()), max_dd_sum_ret=dd,
                pnl_usd=float(sum(x["pnl_usd"] for x in tr)),
                reasons={k: sum(1 for x in tr if x["reason"]==k) for k in ["tp","stop","stop_both","stop_gap","time"]})

def equity(tr):
    eq = EQ0; peak = EQ0; mdd = 0; halt_dd = None; halt_85 = None
    for k, x in enumerate(tr):
        eq += x["pnl_usd"]; peak = max(peak, eq); mdd = max(mdd, peak-eq)
        if halt_dd is None and peak-eq >= HALT: halt_dd = dict(trade_no=k+1, time=x["exit_time"], equity=eq)
        if halt_85 is None and eq <= EQ0-HALT: halt_85 = dict(trade_no=k+1, time=x["exit_time"], equity=eq)
    return dict(start=EQ0, end=eq, max_dd_usd=mdd, halt_peak_to_trough_15=halt_dd, halt_equity_le_85=halt_85)

def block_boot(r, B=5000, blk=10, seed=SEED):
    rng = np.random.default_rng(seed); r = np.asarray(r); n = len(r)
    if n == 0: return None
    blk = min(blk, n); nb = math.ceil(n/blk); means = np.empty(B)
    for b in range(B):
        st = rng.integers(0, n-blk+1, nb)
        means[b] = np.concatenate([r[s:s+blk] for s in st])[:n].mean()
    return dict(block=blk, resamples=B, ci95=[float(np.percentile(means,2.5)), float(np.percentile(means,97.5))],
                p_mean_le_0=float((means<=0).mean()))

# ---- main ----
ALL = backtest()
tIS, tOOS = split(ALL, IS), split(ALL, OOS)
res = {"label": "RESEARCH_ONLY", "candidate": P["candidate_id"], "params_used": pf,
       "data": dict(source="https://data-api.binance.vision/api/v3/klines BTCUSDT 4h SPOT", bars=N, gaps=gaps,
                    first=ts(0).isoformat(), last=ts(N-1).isoformat()),
       "conventions": dict(atr="Wilder RMA of true range, 14", sma="simple 20 of close", signal="bar i close incl. bar i (completed); entry o[i+1]; ATR_at_entry = ATR at bar i",
                           tp_gap_up="filled at TP price (conservative, no gap improvement)", time_stop="exit at open of bar entry+12",
                           cost="entry px*(1+slip), exit px*(1-slip), minus 2*fee", split_by="entry time",
                           dollar_risk="notional*stop_dist_frac, excludes costs and gap slippage")}
res["IS"] = stats(tIS); res["OOS"] = stats(tOOS)
res["IS"]["equity"] = equity(tIS); res["OOS"]["equity"] = equity(tOOS); res["FULL_equity"] = equity(ALL)
res["OOS"]["max_dollar_risk"] = max((x["dollar_risk"] for x in tOOS), default=None)
res["OOS"]["risk_le_2_all"] = all(x["dollar_risk"] <= 2.0+1e-9 for x in ALL)
res["OOS_bootstrap"] = block_boot([x["net_ret"] for x in tOOS])
blocks = [("2025H1",ms(2025,1,1),ms(2025,7,1)),("2025H2",ms(2025,7,1),ms(2026,1,1)),
          ("2026H1",ms(2026,1,1),ms(2026,7,1)),("2026Q3_partial",ms(2026,7,1),ms(2026,10,1))]
res["OOS_blocks"] = {nm: stats(split(ALL,(a,b))) for nm,a,b in blocks}
# sensitivity
sens = {}
for nm, kw in [("fee_0.075", dict(fee=0.00075)), ("stop_slip_2x", dict(stop_slip_mult=2.0)),
               ("fee_0.075_and_stop_slip_2x", dict(fee=0.00075, stop_slip_mult=2.0))]:
    a_ = backtest(**kw); sens[nm] = dict(IS=stats(split(a_,IS)), OOS=stats(split(a_,OOS)),
                                         OOS_boot=block_boot([x["net_ret"] for x in split(a_,OOS)]))
res["sensitivity"] = sens

# baselines
oi = [i for i in range(N) if OOS[0] <= t[i] < OOS[1]]
bh_g = c[oi[-1]]/o[oi[0]] - 1; bh_n = (c[oi[-1]]*(1-SLIP))/(o[oi[0]]*(1+SLIP)) - 1 - 2*FEE
rng = random.Random(SEED)
cand = [i for i in oi if i >= 1 and not np.isnan(atr[i-1]) and i+TS < N]
pool = [run_trade(e, atr[e-1]) for e in (rng.choice(cand) for _ in range(1000))]
pool_r = np.array([x["net_ret"] for x in pool])
nO = len(tOOS); sim_means = []
for _ in range(1000):
    pick = rng.sample(cand, nO)
    sim_means.append(np.mean([run_trade(e, atr[e-1])["net_ret"] for e in pick]))
sim_means = np.array(sim_means); h2m = res["OOS"]["mean"]
base = dict(label="RESEARCH_ONLY",
    buy_hold_OOS=dict(start=ts(oi[0]).isoformat(), end=ts(oi[-1]).isoformat(), gross=float(bh_g), net_after_0_30RT=float(bh_n),
                      usd_on_100_notional=float(100*bh_n)),
    random_entries_1000=dict(desc="1000 uniformly random OOS long entries, same TP/stop/time exits, costs, sizing",
                      mean=float(pool_r.mean()), median=float(np.median(pool_r)), p95_trade=float(np.percentile(pool_r,95)),
                      h2_mean_percentile_vs_single_trades=float((pool_r < h2m).mean()*100)),
    random_portfolios_1000=dict(desc=f"1000 sims x {nO} random OOS entries (n matched to H2 OOS); mean net ret per sim",
                      mean=float(sim_means.mean()), p95=float(np.percentile(sim_means,95)),
                      h2_mean=h2m, h2_percentile=float((sim_means < h2m).mean()*100),
                      beats_95th=bool(h2m > np.percentile(sim_means,95))))
res["baselines_summary"] = base
# verdict
ci = res["OOS_bootstrap"]["ci95"]
ci_pos = ci[0] > 0; beats = base["random_portfolios_1000"]["beats_95th"]
if h2m <= 0 or ci[1] <= 0: v = "REJECT"
elif ci_pos and beats: v = "PASS_CANDIDATE"
elif (not ci_pos) and (not beats) : v = "REJECT"
else: v = "UNKNOWN"
res["verdict_test3"] = dict(verdict=v, oos_mean=h2m, ci95=ci, ci_entirely_above_0=ci_pos, beats_random_95th=beats,
                            risk_paper_bar_0_30pct=bool(h2m >= 0.003),
                            rule="PASS only if CI>0 AND beats random p95; mean<=0 => REJECT; CI incl 0 and fails random => REJECT; else UNKNOWN")
log("IS", json.dumps(res["IS"])); log("OOS", json.dumps(res["OOS"]))
log("BOOT", res["OOS_bootstrap"]); log("BASE", json.dumps(base)); log("VERDICT", res["verdict_test3"])
json.dump(res, open(f"{D}/results.json","w"), indent=2, default=str)
json.dump(base, open(f"{D}/baselines.json","w"), indent=2)
cols = ["entry_time","exit_time","entry","tp","stop","exit","reason","bars_held","gross_ret","net_ret","stop_dist_frac","notional","dollar_risk","pnl_usd"]
with open(f"{D}/oos_trades.csv","w",newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); [w.writerow(x) for x in tOOS]
open(f"{D}/run.log","w").write("\n".join(LOG)+"\n")
