"""T-046 negative-funding BTC spot long backtest. Follows prereg.md (sha 055e3edd...88d2)."""
import zipfile, glob, json, csv, hashlib, math, sys, datetime as dt
import numpy as np
from scipy import stats
H=3600000
IS0,IS1=dt.datetime(2020,1,1,tzinfo=dt.timezone.utc),dt.datetime(2024,7,1,tzinfo=dt.timezone.utc)
OOS1=dt.datetime(2026,10,1,tzinfo=dt.timezone.utc)
ms=lambda d:int(d.timestamp()*1000)
IS_START,OOS_START,END=ms(IS0),ms(IS1),ms(OOS1)
STOP,HOLD,SIZE,CAP=0.012,8,21.0,0.50
COSTS={"base":0.008,"stress":0.010,"info":0.005}

def unit_to_ms(tok):
    n=len(tok.strip())
    if n==13: return int(tok)
    if n==16: return int(tok)//1000
    raise ValueError(f"unknown timestamp unit: {tok!r}")

def parse_klines_lines(lines):
    out=[];units=set()
    for l in lines:
        l=l.strip()
        if not l or not l[0].isdigit(): continue
        p=l.split(","); units.add(len(p[0])); out.append((unit_to_ms(p[0]),float(p[1]),float(p[2]),float(p[3]),float(p[4])))
    if len(units)>1: raise ValueError(f"mixed units in file: {units}")
    return out

def load_klines(sym,datadir="data"):
    rows=[]
    for f in sorted(glob.glob(f"{datadir}/{sym}-1h-*.zip")):
        z=zipfile.ZipFile(f); rows+=parse_klines_lines(z.read(z.namelist()[0]).decode().splitlines())
    a=np.array(rows); validate(a[:,0].astype(np.int64)); return a

def validate(t):
    d=np.diff(t)
    if (d==0).any(): raise ValueError("duplicate bars")
    if (d<0).any(): raise ValueError("out-of-order bars")
    if (d%H!=0).any(): raise ValueError("misaligned bars")

def gaps(t):
    d=np.diff(t); i=np.where(d!=H)[0]
    return [(int(t[k]),int(t[k+1]),int(d[k]//H-1)) for k in i]

def load_funding(sym,datadir="data"):
    rows=[]
    for f in sorted(glob.glob(f"{datadir}/{sym}-fundingRate-*.zip")):
        z=zipfile.ZipFile(f)
        for l in z.read(z.namelist()[0]).decode().splitlines():
            if l and l[0].isdigit():
                p=l.split(","); rows.append((unit_to_ms(p[0]),float(p[2])))
    a=np.array(rows); t=a[:,0].astype(np.int64)
    if (np.diff(t)<=0).any(): raise ValueError("funding dup/out-of-order")
    return a

def sim_entry(k,t,o,h,l,c):
    """Simulate from entry bar index k. Returns dict or None if window incomplete/gapped (fail closed)."""
    if k+HOLD>len(t): return None
    if t[k+HOLD-1]-t[k]!=(HOLD-1)*H: return None   # gap inside holding window -> no fill (fail closed)
    e=o[k]; sp=e*(1-STOP)
    for j in range(k,k+HOLD):
        if o[j]<sp: return dict(entry_i=k,exit_i=j,entry=e,exit=o[j],reason="gap_stop",exit_time=int(t[j]))
        if l[j]<=sp: return dict(entry_i=k,exit_i=j,entry=e,exit=sp,reason="stop",exit_time=int(t[j])+H)
    j=k+HOLD-1
    return dict(entry_i=k,exit_i=j,entry=e,exit=c[j],reason="time",exit_time=int(t[j])+H)

def backtest(K,F,start=IS_START,end=END):
    t=K[:,0].astype(np.int64);o,h,l,c=K[:,1],K[:,2],K[:,3],K[:,4]
    trades=[];signals=[];skipped_gap=0;free=start
    for ft,r in F:
        ft=int(ft)
        if r>=0 or ft<start: continue
        k=int(np.searchsorted(t,ft,side="right"))  # first open_time strictly > ft
        if k>=len(t) or t[k]>=end: continue
        if t[k]-ft>H: skipped_gap+=1; signals.append((ft,r,"no_bar_within_1h"));continue  # entry bar missing (gap)
        if t[k]<free: signals.append((ft,r,"in_position"));continue
        tr=sim_entry(k,t,o,h,l,c)
        if tr is None or tr["exit_time"]>end: skipped_gap+=1; signals.append((ft,r,"gap_window"));continue
        tr.update(funding_time=ft,funding_rate=r,entry_time=int(t[k])); trades.append(tr); signals.append((ft,r,"trade"))
        free=tr["exit_time"]
    for tr in trades:
        tr["gross"]=tr["exit"]/tr["entry"]-1
        for n,cst in COSTS.items(): tr["net_"+n]=tr["gross"]-cst; tr["pnl_"+n]=SIZE*tr["net_"+n]
        tr["breach"]=bool(SIZE*(tr["net_stress"])<-CAP or SIZE*tr["net_base"]<-CAP)
        tr["sample"]="IS" if tr["entry_time"]<OOS_START else "OOS"
    return trades,signals,skipped_gap

def block_boot_p(x,B=10000,bl=24,seed=46):
    rng=np.random.default_rng(seed);n=len(x);x0=x-x.mean();nb=math.ceil(n/bl)
    st=rng.integers(0,n-bl+1,size=(B,nb)); idx=(st[:,:,None]+np.arange(bl)).reshape(B,-1)[:,:n]
    bm=x0[idx].mean(1); return float((np.sum(bm>=x.mean())+1)/(B+1))

def tstats(x):
    n=len(x);m=float(x.mean());sd=float(x.std(ddof=1));tv=m/(sd/math.sqrt(n));p=float(stats.t.sf(tv,n-1))
    return dict(n=n,mean=m,sd=sd,t=tv,p_t=p,p_boot=block_boot_p(x),p_bonf_m7=min(1.0,p*7))

def random_baseline(K,n,seeds=1000):
    t=K[:,0].astype(np.int64);o,h,l,c=K[:,1],K[:,2],K[:,3],K[:,4]
    cand=np.where((t>=OOS_START)&(t+HOLD*H<=END))[0]
    sims={int(k):sim_entry(int(k),t,o,h,l,c) for k in cand}
    means=[]
    for s in range(seeds):
        rng=np.random.default_rng(s);perm=rng.permutation(cand);chosen=[]
        for k in perm:
            tr=sims[int(k)]
            if tr is None: continue
            if all(tr["exit_time"]<=t[ck] or sims[ck]["exit_time"]<=t[k] for ck in chosen): chosen.append(int(k))
            if len(chosen)==n: break
        if len(chosen)<n: raise RuntimeError("baseline could not place n trades")
        means.append(np.mean([sims[k]["exit"]/sims[k]["entry"]-1-COSTS["base"] for k in chosen]))
    return np.array(means)

def iso(x): return dt.datetime.fromtimestamp(x/1000,dt.timezone.utc).strftime("%Y-%m-%d %H:%M")

def main():
    K=load_klines("BTCUSDT");F=load_funding("BTCUSDT")
    g=gaps(K[:,0].astype(np.int64));oos_g=[x for x in g if x[1]>OOS_START]
    if oos_g: print("DATA BLOCKED: OOS gaps",oos_g);sys.exit(2)
    trades,signals,skg=backtest(K,F)
    for tr in trades:
        assert tr["entry_time"]>tr["funding_time"]
    O=[x for x in trades if x["sample"]=="OOS"];I=[x for x in trades if x["sample"]=="IS"]
    res={"prereg_sha256":hashlib.sha256(open("prereg.md","rb").read()).hexdigest(),
         "funding_timestamp_column":"calc_time","bars_btc":len(K),"funding_rows_btc":len(F),
         "spot_gaps_btc":[[iso(a),iso(b),m] for a,b,m in g],"signals_neg_funding":sum(1 for s in signals),
         "signals_skipped_gap":skg,"signals_skipped_in_position":sum(1 for s in signals if s[2]=="in_position"),
         "n_trades_total":len(trades)}
    for nm in COSTS:
        res["OOS_"+nm]=tstats(np.array([x["net_"+nm] for x in O]))
        res["IS_"+nm]={"n":len(I),"mean":float(np.mean([x["net_"+nm] for x in I]))}
    res["OOS_gross_mean"]=float(np.mean([x["gross"] for x in O]))
    n=len(O);sd=res["OOS_base"]["sd"]
    res["power_delta_0.30pct_actual_sigma"]=float(stats.norm.cdf(math.sqrt(n)*0.003/sd-1.645))
    res["n_required_80pct_actual_sigma"]=float(((1.645+0.84)*sd/0.003)**2)
    bm=random_baseline(K,n);m=res["OOS_base"]["mean"]
    res["baseline"]={"seeds":1000,"mean_of_means":float(bm.mean()),"p95":float(np.percentile(bm,95)),
                     "strategy_percentile":float((bm<m).mean()*100)}
    res["loss_cap_breaches"]=sum(x["breach"] for x in trades);res["oos_breaches"]=sum(x["breach"] for x in O)
    res["exit_reasons_oos"]={r:sum(1 for x in O if x["reason"]==r) for r in ["time","stop","gap_stop"]}
    res["max_loss_usd_stress"]=float(min(x["pnl_stress"] for x in trades))
    # ETH descriptive
    KE=load_klines("ETHUSDT");FE=load_funding("ETHUSDT");te,_,_=backtest(KE,FE)
    OE=[x for x in te if x["sample"]=="OOS"]
    res["ETH_descriptive"]={"OOS_n":len(OE),"OOS_mean_base":float(np.mean([x["net_base"] for x in OE])),
        "IS_mean_base":float(np.mean([x["net_base"] for x in te if x["sample"]=="IS"]))}
    with open("trades.csv","w",newline="") as f:
        w=csv.writer(f);cols=["sample","funding_time","funding_rate","entry_time","entry","exit_time","exit","reason","gross","net_base","net_stress","net_info","pnl_base","pnl_stress","breach"]
        w.writerow(cols)
        for x in trades: w.writerow([iso(x[k]) if k.endswith("_time") else x[k] for k in cols])
    json.dump(res,open("results.json","w"),indent=1);print(json.dumps(res,indent=1))
if __name__=="__main__": main()
