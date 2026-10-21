# H6-NR7BO v0 backtest strictly per params.json (paper only). Reuses gate.py mechanics.
import glob,zipfile,json,hashlib,re,pandas as pd,numpy as np
P=json.load(open("params.json")); SHA=hashlib.sha256(open("params.json","rb").read()).hexdigest()
HOLD=pd.Timestamp("2026-10-01")  # nothing at/after this is loaded
SY=P["markets"]["symbols"]; RISK=P["sizing"]["risk_usd"]; CAP=100.0; MINN=5.0
CB=P["costs"]["base_round_trip_pct"]/100; CS=P["costs"]["stress_round_trip_pct"]/100
PR=P["pass_rules"]["per_symbol_all_required"]; BB=PR["block_bootstrap"]; RB=PR["random_baseline"]
def load(s,iv):
    l=[]
    for f in sorted(glob.glob(f"data/{s}-{iv}-*.zip")):
        ym=re.search(r"(\d{4}-\d{2})\.zip",f).group(1)
        if ym>"2026-09": continue
        z=zipfile.ZipFile(f);l.append(pd.read_csv(z.open(z.namelist()[0]),header=None))
    d=pd.concat(l);t=d[0].astype('int64');t=t.where(t<1e14,t//1000)
    d.index=pd.to_datetime(t,unit="ms");d=d[~d.index.duplicated()].sort_index()[[1,2,3,4]].astype(float);d.columns=list("ohlc")
    return d[d.index<HOLD]
H={};Q={};DD={};NR={};RNG={}
for s in SY:
    H[s]=load(s,"1h");Q[s]=load(s,"15m")
    dd=H[s].resample("1D").agg({"o":"first","h":"max","l":"min","c":"last"});DD[s]=dd;RNG[s]=dd.h-dd.l
    NR[s]=RNG[s]<=RNG[s].rolling(7).min()
def sim(s,D,worst=False,cost=CB):
    h,q,dd=H[s],Q[s],DD[s];Pd=D-pd.Timedelta(days=1);ph,pl=dd.h.loc[Pd],dd.l.loc[Pd];end=D+pd.Timedelta(days=1)
    hd=h[(h.index>=D)&(h.index<end)];br=hd[hd.c>ph]
    if br.empty: return {"entered":False,"reason":"no_breakout"}
    t=br.index[0]+pd.Timedelta(hours=1)
    if t>=end: return {"entered":False,"reason":"breakout_on_last_hour"}
    q2=q.loc[t+pd.Timedelta(minutes=15)];fill=q2.h if worst else max(h.o.loc[t],q2.c);ft=t+pd.Timedelta(minutes=30)
    w=q[(q.index>=ft)&(q.index<end)]
    if fill<=pl: ex,kind=fill,"stop_immediate"
    else:
        hit=w[w.l<=pl]
        if not hit.empty: b=hit.iloc[0];ex=min(pl,b.o);kind="stop"
        else: ex,kind=w.c.iloc[-1],"time"
    sd=(fill-pl)/fill
    notional=CAP if sd<=0 else RISK/sd; capped=notional>CAP; notional=min(notional,CAP)
    if notional<MINN: return {"entered":False,"reason":"skip_lt5","date":str(D.date())}
    g=ex/fill-1;n=g-cost
    return {"entered":True,"date":str(D.date()),"sym":s,"breakout_bar":str(br.index[0]),"fill_time":str(ft),"fill":fill,"stop":pl,"exit":ex,"exit_kind":kind,
            "notional":notional,"capped":bool(capped),"gross":g,"net":n,"pnl_usd":notional*n,"cost_usd":notional*cost,"risk_usd":min(RISK,notional*max(sd,0))}
def days(s,a,b,nr7=True):
    out=[]
    for D in pd.date_range(a,b):
        Pd=D-pd.Timedelta(days=1)
        if Pd not in NR[s].index or RNG[s].loc[Pd-pd.Timedelta(days=6):Pd].shape[0]<7 or pd.isna(RNG[s].loc[Pd]): continue
        if bool(NR[s].loc[Pd])==nr7: out.append(D)
    return out
def boot(x,seed):
    x=np.asarray(x);n=len(x);L=BB["block_length_trades"]
    if n==0: return [None,None]
    rng=np.random.default_rng(seed);nb=int(np.ceil(n/L));st=rng.integers(0,n,(BB["reps"],nb))
    idx=(st[:,:,None]+np.arange(L)[None,None,:])%n;m=x[idx.reshape(BB["reps"],-1)[:,:n]].mean(1)
    a=(1-BB["ci"])/2;return [float(np.quantile(m,a)),float(np.quantile(m,1-a))]
def baseline(pool,k,seed):
    # pool: list of net (or None if no trade) per random day; draw k days w/o replacement; mean net over trades taken
    rng=np.random.default_rng(seed);v=np.array([np.nan if p is None else p for p in pool]);out=[]
    k=min(k,len(v))
    for _ in range(RB["draws"]):
        s=v[rng.choice(len(v),k,replace=False)];s=s[~np.isnan(s)];out.append(s.mean() if len(s) else np.nan)
    return np.array(out)
def combine(tr):  # same-day conflict rule
    by={};kept=[];conf=0
    for t in tr: by.setdefault(t["date"],[]).append(t)
    for d,ts in sorted(by.items()):
        if len(ts)==2 and (sum(t["notional"] for t in ts)>100 or sum(t["risk_usd"] for t in ts)>2):
            ts=sorted(ts,key=lambda t:(t["breakout_bar"],SY.index(t["sym"])));kept.append(ts[0]);conf+=1
        else: kept+=ts
    return sorted(kept,key=lambda t:t["fill_time"]),conf
def stats(tr,nsig,skip5,attempts):
    net=[t["net"] for t in tr];n=len(tr)
    return {"n_trades":n,"n_signal_days":nsig,"mean_gross_pct":100*float(np.mean([t["gross"] for t in tr])) if n else None,
      "mean_net_pct":100*float(np.mean(net)) if n else None,"median_net_pct":100*float(np.median(net)) if n else None,
      "mean_cost_pct_of_0.50_risk":100*float(np.mean([t["cost_usd"] for t in tr]))/RISK if n else None,
      "share_capped_100":float(np.mean([t["capped"] for t in tr])) if n else None,
      "share_skipped_lt5":skip5/attempts if attempts else 0.0,"n_skipped_lt5":skip5,
      "exits":{k:sum(t["exit_kind"]==k for t in tr) for k in ["stop","stop_immediate","time"]}}
def risk(tr):
    p=np.array([t["pnl_usd"] for t in tr]);eq=np.cumsum(p);dd=float((np.maximum.accumulate(np.r_[0,eq])[1:]-eq).max()) if len(p) else 0
    day={}
    for t in tr: day[t["date"]]=day.get(t["date"],0)+t["pnl_usd"]
    return {"total_pnl_usd":float(p.sum()),"max_loss_per_trade_usd":float(-p.min()) if len(p) else 0,"n_trades_loss_gt_1usd":int((p<-1).sum()),
      "max_drawdown_usd":dd,"halt_15usd_hit(drawdown>=15 or cum<=-15)":bool(dd>=15 or (len(eq) and eq.min()<=-15)),
      "min_cum_pnl_usd":float(eq.min()) if len(p) else 0,"any_utc_day_loss_gt_2usd":bool(any(v<-2 for v in day.values())),"worst_day_usd":float(min(day.values())) if day else 0}
def run(per,a,b):
    R={};alltr={"base":[],"x2":[],"worst":[]};allsig=0;sk={"base":[0,0]};pools=[]
    for i,s in enumerate(SY):
        sig=days(s,a,b,True);allsig+=len(sig)
        res={k:[sim(s,D,worst=(k=="worst"),cost=CS if k=="x2" else CB) for D in sig] for k in alltr}
        tr={k:[r for r in v if r["entered"]] for k,v in res.items()}
        sk5=sum(r.get("reason")=="skip_lt5" for r in res["base"]);att=sum(r.get("reason") in (None,"skip_lt5") for r in res["base"])
        sk["base"][0]+=sk5;sk["base"][1]+=att
        st=stats(tr["base"],len(sig),sk5,att);ci=boot([t["net"] for t in tr["base"]],BB["seed"])
        pool=[ (r["net"] if r["entered"] else None) for r in (sim(s,D) for D in days(s,a,b,False))];pools+=pool
        bl=baseline(pool,len(sig),RB["seed"]);m=np.mean([t["net"] for t in tr["base"]]) if tr["base"] else np.nan
        pct=float(100*np.mean(bl[~np.isnan(bl)]<=m));q975=float(np.nanpercentile(bl,97.5))
        rob={k:100*float(np.mean([t["net"] for t in tr[k]])) if tr[k] else None for k in ["x2","worst"]}
        rob["worst_n"]=len(tr["worst"])
        n=len(tr["base"]);enough=n>=PR["min_oos_trades"]
        chk={"n>=30":enough,"mean_net>=0.30%":bool(n and 100*m>=PR["mean_net_per_trade_pct_min"]),"boot_lower>0":bool(ci[0] is not None and ci[0]>0),"mean>=baseline_p97.5":bool(n and m>=q975)}
        verdict=("PASS" if all(chk.values()) else "FAIL") if enough else "INSUFFICIENT_DATA = FAIL"
        robust="ROBUST" if all(v is not None and v>=0 for v in [rob["x2"],rob["worst"]]) else "NOT ROBUST"
        R[s]={**st,"boot95_ci_net_pct":[100*c if c is not None else None for c in ci],"baseline_percentile":pct,"baseline_p97.5_net_pct":100*q975,"baseline_pool_days":len(pool),
              "robust_mean_net_pct":rob,"robustness":robust,"checks":chk,"verdict":verdict}
        for k in alltr: alltr[k]+=tr[k]
    C={};ctr={}
    for k in alltr: ctr[k],cf=combine(alltr[k]); C.setdefault("same_day_conflicts_skipped",{})[k]=cf
    st=stats(ctr["base"],allsig,*sk["base"]);ci=boot([t["net"] for t in ctr["base"]],BB["seed"])
    bl=baseline(pools,allsig,RB["seed"]);m=np.mean([t["net"] for t in ctr["base"]])
    C.update(st);C["boot95_ci_net_pct"]=[100*c for c in ci];C["baseline_percentile"]=float(100*np.mean(bl[~np.isnan(bl)]<=m));C["baseline_note"]="pooled BTC+ETH non-NR7 days, sample=total NR7 days, no conflict rule"
    C["robust_mean_net_pct"]={k:100*float(np.mean([t["net"] for t in ctr[k]])) for k in ["x2","worst"]}
    C["risk_base"]=risk(ctr["base"]);C["risk_x2"]=risk(ctr["x2"]);C["risk_worst"]=risk(ctr["worst"])
    R["COMBINED"]=C;R["_trades_combined_base"]=ctr["base"];return R
out={"strategy":"H6-NR7BO","variant":"v0","test_number":6,"params_sha256":SHA,"max_data_ts":{s:str(Q[s].index.max()) for s in SY},
     "IS":run("IS",*P["periods"]["IS"]),"OOS":run("OOS",*P["periods"]["OOS"])}
ver={s:out["OOS"][s]["verdict"] for s in SY};out["OOS_verdict"]="PASS" if all(v=="PASS" for v in ver.values()) and all(out["OOS"][s]["robustness"]=="ROBUST" for s in SY) else "FAIL"
json.dump(out,open("results.json","w"),indent=1,default=str)
for per in ["IS","OOS"]:
    for k,v in out[per].items():
        if not k.startswith("_"): print(per,k,json.dumps(v,default=str))
print("OOS_verdict",out["OOS_verdict"],ver,SHA)
