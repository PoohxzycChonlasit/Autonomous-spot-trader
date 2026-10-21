# Timestamp/structure-only checks after DATA BLOCKED (no signals, no thresholds, no returns computed).
import json,numpy as np,pandas as pd,run_t053r3 as R
out={}
K,ku,kd=R.load_klines("klines_5m"); MK,mu,_=R.load_klines("markPriceKlines_5m"); P,pu,_=R.load_klines("premiumIndexKlines_1h")
out["unit_digits_count"]={n:{str(d):list(u.values()).count(d) for d in (13,16)} for n,u in (("klines_5m",ku),("mark_5m",mu),("premium_1h",pu))}
try:
    F,fu,fbad,fl=R.load_funding(); out["funding"]=dict(rows=len(F),units={str(d):list(fu.values()).count(d) for d in (13,16)},interval_mismatches=fbad,examples=fl,intervals=sorted(map(int,F.funding_interval_hours.unique())))
except R.Blocked as e: out["funding"]=str(e)
b=K[(K.open_time>=1735686000000)&(K.open_time<=1735693200000)]
out["boundary_2024_12_2025_01_klines5m"]=dict(bars=len(b),contiguous=bool(len(b)==25 and (np.diff(b.open_time)==R.M5).all()))
g=np.diff(K.open_time.values); out["kline5m_gaps"]=[[str(pd.Timestamp(int(K.open_time.values[i]),unit="ms")),int(g[i]//R.M5-1)] for i in np.where(g!=R.M5)[0]]
out["kline5m_dups_dropped"]=kd
M,chk,d,f=R.load_metrics(); g=np.arange(M.ts.min(),R.END,R.M5)
oos=g[g>=1719792000000]; out["metrics_missing_5m_rows"]=dict(all=int((~np.isin(g,M.ts.values)).sum()),oos=int((~np.isin(oos,M.ts.values)).sum()),oos_expected=len(oos))
json.dump(out,open("integrity_only.json","w"),indent=1); print(json.dumps(out)[:2500])
