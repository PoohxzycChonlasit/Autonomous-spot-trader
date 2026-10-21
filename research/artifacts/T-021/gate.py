import glob,zipfile,json,pandas as pd,numpy as np
def load(s,iv):
    l=[]
    for f in sorted(glob.glob(f"data/{s}-{iv}-*.zip")):
        z=zipfile.ZipFile(f);l.append(pd.read_csv(z.open(z.namelist()[0]),header=None))
    d=pd.concat(l);t=d[0].astype('int64');t=t.where(t<1e14,t//1000)
    d.index=pd.to_datetime(t,unit="ms");d=d[~d.index.duplicated()].sort_index()[[1,2,3,4]].astype(float);d.columns=list("ohlc")
    return d[d.index<"2025-01-01"]
res={}
for s in ["BTCUSDT","ETHUSDT"]:
    h=load(s,"1h");q=load(s,"15m")
    dd=h.resample("1D").agg({"o":"first","h":"max","l":"min","c":"last"});rng=dd.h-dd.l
    nr7=rng<=rng.rolling(7).min()
    tr=[]
    for D in pd.date_range("2023-01-01","2024-12-31"):
        P=D-pd.Timedelta(days=1)
        if P not in nr7.index or not nr7.loc[P] or rng.loc[P-pd.Timedelta(days=6):P].shape[0]<7: continue
        ph,pl=dd.h.loc[P],dd.l.loc[P];hd=h[(h.index>=D)&(h.index<D+pd.Timedelta(days=1))]
        br=hd[hd.c>ph]
        if br.empty: tr.append({"date":str(D.date()),"signal":True,"entered":False,"reason":"no_breakout"});continue
        t=br.index[0]+pd.Timedelta(hours=1);end=D+pd.Timedelta(days=1)
        if t>=end: tr.append({"date":str(D.date()),"signal":True,"entered":False,"reason":"breakout_on_last_hour"});continue
        q2=q.loc[t+pd.Timedelta(minutes=15)];fill=max(h.o.loc[t],q2.c);ft=t+pd.Timedelta(minutes=30)
        w=q[(q.index>=ft)&(q.index<end)];ex=None;kind="time"
        if fill<=pl: ex,kind=fill,"stop_immediate"
        else:
            hit=w[w.l<=pl]
            if not hit.empty: b=hit.iloc[0];ex=min(pl,b.o);kind="stop"
            else: ex=w.c.iloc[-1]
        tr.append({"date":str(D.date()),"signal":True,"entered":True,"breakout_hour_utc":str(br.index[0]),"fill":fill,"stop":pl,"exit":ex,"exit_kind":kind,"abs_move":abs(ex-fill)/fill})
    e=[x for x in tr if x["entered"]];m=float(np.mean([x["abs_move"] for x in e])) if e else 0
    n=len(e);exp=n*21/24
    res[s]={"nr7_days_IS":len(tr),"entries":n,"no_breakout":sum(x.get("reason")=="no_breakout" for x in tr),
      "breakout_last_hour_skipped":sum(x.get("reason")=="breakout_on_last_hour" for x in tr),
      "exits_stop":sum(x.get("exit_kind","").startswith("stop") for x in e),"exits_time":sum(x.get("exit_kind")=="time" for x in e),
      "mean_abs_move_pct":round(100*m,3),"median_abs_move_pct":round(100*float(np.median([x["abs_move"] for x in e])),3) if e else None,
      "expected_oos_trades":round(exp,1),"pass_move_gt_0.60pct":m>0.006,"pass_oos_ge_30":exp>=30,"gate_pass":m>0.006 and exp>=30,
      "max_data_ts":str(q.index.max()),"trades":tr}
out={"task":"T-021","strategy":"H6-NR7BO","IS":["2023-01-01","2024-12-31"],"no_pnl":True,"symbols":res}
json.dump(out,open("T-021_gate.json","w"),indent=1,default=str)
for s,r in res.items(): print(s,{k:v for k,v in r.items() if k!="trades"})
