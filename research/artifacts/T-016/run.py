import json,urllib.request,time,bisect,datetime as dt
S0=int(dt.datetime(2022,1,1,tzinfo=dt.timezone.utc).timestamp()*1000)
END=int(dt.datetime(2025,1,1,tzinfo=dt.timezone.utc).timestamp()*1000)-1
IS0=int(dt.datetime(2023,1,1,tzinfo=dt.timezone.utc).timestamp()*1000)
out={"task":"T-016","strategy":"H5-FUND","pnl_computed":False,"window":"2023-01-01..2024-12-31 UTC","assets":{}}
for a in["BTC","ETH"]:
  rows=[];st=S0
  while True:
    u=f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={a}USDT&startTime={st}&endTime={END}&limit=1000"
    d=json.load(urllib.request.urlopen(u))
    if not d:break
    rows+=d;st=d[-1]["fundingTime"]+1
    if len(d)<1000:break
    time.sleep(.3)
  rows=[r for r in rows if r["fundingTime"]<=END]
  json.dump(rows,open(f"funding_{a}_is.json","w"))
  t=[r["fundingTime"] for r in rows];f=[float(r["fundingRate"]) for r in rows]
  S=[(t[i],f[i]+f[i-1]+f[i-2]) for i in range(2,len(t))]
  ts=[x[0] for x in S];D=86400000
  sig=[]
  for i,(ti,si) in enumerate(S):
    if ti<IS0:continue
    lo=bisect.bisect_left(ts,ti-365*D);hist=sorted(x[1] for x in S[lo:i])
    if not hist or (ti-ts[lo])<300*D:continue
    import math;k=0.1*(len(hist)-1);th=hist[int(math.floor(k))]+(hist[min(int(math.floor(k))+1,len(hist)-1)]-hist[int(math.floor(k))])*(k-math.floor(k))
    if si<th:sig.append(ti)
  trades=[];free=0
  for ti in sig:
    e=(ti//D+1)*D
    if e>END:continue
    if e>=free:trades.append(e);free=e+5*D
  yr=lambda y:sum(1 for e in trades if dt.datetime.utcfromtimestamp(e/1000).year==y)
  pm=len(trades)/24
  out["assets"][a]={"funding_records":len(rows),"first":rows[0]["fundingTime"],"last":rows[-1]["fundingTime"],"raw_signal_settlements":len(sig),"raw_2023":sum(1 for x in sig if x<IS0+365*D),"raw_2024":sum(1 for x in sig if x>=IS0+365*D),"trades":len(trades),"trades_2023":yr(2023),"trades_2024":yr(2024),"trades_per_month":round(pm,3),"extrapolated_oos_21m":round(pm*21,1),"likely_ge_30":pm*21>=30}
json.dump(out,open("T-016_signal_count.json","w"),indent=1)
L=["# T-016 H5-FUND signal count (IS only, no PnL)",""]+[f"- {a}: {json.dumps(v)}" for a,v in out["assets"].items()]+["","Notes: thresholds point-in-time from prior 365d S values (>=300d history), linear-interp 10th pct; entry next 00:00 UTC; 5d hold no overlap; no prices/returns used. Data fetched 2022-01-01..2024-12-31 only."]
open("report.md","w").write("\n".join(L))
print(json.dumps(out,indent=1))
