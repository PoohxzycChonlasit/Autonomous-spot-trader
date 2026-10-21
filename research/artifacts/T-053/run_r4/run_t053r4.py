# T-053 r3 run, per prereg_r3.md sha256 851bc6e4...9d17. Vision data only; nothing after 2026-09-30.
import zipfile,io,glob,json,hashlib,sys,os,csv,math
import numpy as np, pandas as pd
ROOT=os.path.dirname(os.path.abspath(__file__)); D=ROOT+"/data/"
PRE=ROOT+"/../prereg_r3.md"; PSHA="851bc6e4cfdc65e5b96aabed1832af5ab3b03cb7229f748565594e769bf09d17"
M5=300_000; H1=3_600_000; DAY=86_400_000
IS0,IS1=pd.Timestamp("2021-12-01",tz="UTC"),pd.Timestamp("2024-07-01",tz="UTC")
OOS1=pd.Timestamp("2026-10-01",tz="UTC")
def ms(t): return int(t.value//1_000_000)
END=ms(OOS1)
STOP=0.010; GAPX=0.004; BASE=0.002; STRESS=0.004; STEP=0.001; NMIN=20.0; NMAX=25.6; NREQ=99
class Blocked(Exception): pass
def rd(p):
    z=zipfile.ZipFile(p); return pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
def unit(col,name):
    dg=col.astype("int64").astype(str).str.len().unique()
    if len(dg)!=1 or dg[0] not in (13,16): raise Blocked(f"unit detect fail {name} digits={dg}")
    return col.astype("int64")//(1000 if dg[0]==16 else 1), int(dg[0])
def load_klines(kind):
    out=[];units={}
    for p in sorted(glob.glob(D+kind+"__*.zip")):
        f=rd(p)
        if "open_time" not in f.columns:
            KC=["open_time","open","high","low","close","volume","close_time","quote_volume","count","taker_buy_volume","taker_buy_quote_volume","ignore"]
            z=zipfile.ZipFile(p); f=pd.read_csv(io.BytesIO(z.read(z.namelist()[0])),header=None)
            if f.shape[1]!=12 or not str(f.iloc[0,0]).isdigit(): raise Blocked("unrecognised kline layout "+p)
            f.columns=KC
        f["open_time"],u=unit(f["open_time"],p); units[os.path.basename(p)]=u
        out.append(f[["open_time","open","high","low","close"]])
    k=pd.concat(out).sort_values("open_time")
    nd=int(k.duplicated("open_time").sum()); k=k.drop_duplicates("open_time")
    k=k[k.open_time<END].reset_index(drop=True); return k,units,nd
def load_funding():
    out=[];units={}
    for p in sorted(glob.glob(D+"fundingRate__*.zip")):
        f=rd(p)
        if list(f.columns)!=["calc_time","funding_interval_hours","last_funding_rate"]: raise Blocked("funding columns "+p+str(list(f.columns)))
        if f.isna().any().any(): raise Blocked("funding NaN "+p)
        f["calc_time"],u=unit(f["calc_time"],p); units[os.path.basename(p)]=u; out.append(f)
    f=pd.concat(out).sort_values("calc_time").drop_duplicates("calc_time"); f=f[f.calc_time<END].reset_index(drop=True)
    d=np.diff(f.calc_time.values); exp=f.funding_interval_hours.values[1:]*H1
    bad=np.abs(d-exp)>60_000
    return f,units,int(bad.sum()),[(int(f.calc_time.values[i]),int(d[i]),int(exp[i])) for i in np.where(bad)[0][:20]]
def load_metrics():
    out=[];chk=[];dups=0;fails=[]
    for p in sorted(glob.glob(D+"metrics__*.zip")):
        day=os.path.basename(p)[-14:-4]; f=rd(p)
        f["t"]=pd.to_datetime(f.create_time,utc=True,format="%Y-%m-%d %H:%M:%S")
        f=f.sort_values("t"); nd=int(f.duplicated("t").sum()); f=f.drop_duplicates("t"); dups+=nd
        # MISSING-DATA RULE (r4): day excluded if > 5% of 288 expected 5m rows missing (rows on own date only)
        own=int((f.t.dt.strftime("%Y-%m-%d")==day).sum()); ok=(288-own)<=14
        chk.append(dict(file=os.path.basename(p),rows=len(f),dups_dropped=nd,rows_on_date=own,excluded=not ok))
        if not ok: fails.append(day)
        out.append(f)
    m=pd.concat(out).sort_values("t").drop_duplicates("t"); m["ts"]=((m.t-pd.Timestamp(0,tz="UTC"))//pd.Timedelta(milliseconds=1)).astype("int64")
    return m.reset_index(drop=True),chk,dups,fails
def build(K,F,P,MT,lag_bars=1):
    """Features at each decision time t = open_time of entry bar (= close of bar before). lag_bars=1 is the prereg lag."""
    t=K.open_time.values; L=lag_bars*M5
    mt=MT.set_index("ts"); grid=np.arange(MT.ts.min(),MT.ts.max()+M5,M5); mg=mt.reindex(grid)
    oi=mg.sum_open_interest.values; tl=mg.count_toptrader_long_short_ratio.values; tk=mg.sum_taker_long_short_vol_ratio.values
    ser=pd.Series(tk,index=grid)
    tk1=ser.rolling(12,min_periods=12).mean().values
    tk4=ser.shift(12).rolling(48,min_periods=48).mean().values
    oich=oi/pd.Series(oi,index=grid).shift(48).values-1
    idx=(t-L-grid[0])//M5; valid=(idx>=0)&(idx<len(grid))&((t-L)%M5==0)
    ii=np.clip(idx,0,len(grid)-1)
    X=pd.DataFrame(dict(t=t,oich=np.where(valid,oich[ii],np.nan),tl=np.where(valid,tl[ii],np.nan),
        tk1=np.where(valid,tk1[ii],np.nan),tk4=np.where(valid,tk4[ii],np.nan)))
    # funding: last settled calc_time <= t-(L-5m) ; at prereg lag (L=5m) => calc_time <= t
    fi=np.searchsorted(F.calc_time.values,t-(L-M5),side="right")-1
    X["fund"]=np.where(fi>=0,F.last_funding_rate.values[np.clip(fi,0,None)],np.nan)
    # premium: last closed 1h bar with close (open+1h) <= t-L
    po=P.open_time.values; pi=np.searchsorted(po+H1,t-L,side="right")-1
    X["prem"]=np.where(pi>=0,P.close.values[np.clip(pi,0,None)].astype(float),np.nan)
    # MISSING-DATA RULE (r4): premium bar must be exactly the last closed hour, no forward-fill
    X.loc[(pi<0)|(P.open_time.values[np.clip(pi,0,None)]!=((t-L)//H1)*H1-H1),"prem"]=np.nan
    return X
def thresholds(X,el):
    s=X[(X.t>=ms(IS0))&(X.t<ms(IS1))&el]  # MISSING-DATA RULE (r4): eligible decisions only
    q=lambda c,p: float(np.nanpercentile(s[c].values,p))
    return dict(fund80=q("fund",80),fund20=q("fund",20),prem80=q("prem",80),prem20=q("prem",20),oi80=q("oich",80),tl80=q("tl",80),tl20=q("tl",20))
def eligible(X,excl):
    # MISSING-DATA RULE (r4): decision eligible only if all required inputs present and its UTC day not excluded
    day=pd.to_datetime(X.t.values,unit="ms",utc=True).strftime("%Y-%m-%d")
    exd=np.isin(day,list(excl)); miss=X[["fund","prem","oich","tl","tk1","tk4"]].isna().any(axis=1).values
    return ~exd&~miss, exd, miss&~exd
def signals(X,T):
    sh=(X.fund>T["fund80"])&(X.prem>T["prem80"])&(X.oich>T["oi80"])&(X.tl>T["tl80"])&(X.tk1<X.tk4)
    lo=(X.fund<T["fund20"])&(X.prem<T["prem20"])&(X.oich>T["oi80"])&(X.tl<T["tl20"])&(X.tk1>X.tk4)
    return np.where(sh,-1,np.where(lo,1,0))
def trade(K,F,MK,i,side,H,stress_gap=GAPX):
    """Entry at open of bar i; returns dict or (None, reason)."""
    o,h,l,c,t=K.o,K.h,K.l,K.c,K.t; nb=H//M5
    if i+nb>=len(t) or t[i+nb]-t[i]!=H: return None,"data_gap"
    e=o[i]; q=math.ceil(round(NMIN/e/STEP,9))*STEP; N=q*e
    if N>NMAX+1e-9: return None,"size_skip"
    sp=e*(1-side*STOP); xp=None; typ="time"; gap=0.0
    for j in range(i,i+nb):
        if side==1:
            if o[j]<=sp: xp=o[j]*(1-stress_gap); typ="gap_stop"; gap=sp/o[j]-1; break
            if l[j]<=sp: xp=sp; typ="stop"; break
        else:
            if o[j]>=sp: xp=o[j]*(1+stress_gap); typ="gap_stop"; gap=o[j]/sp-1; break
            if h[j]>=sp: xp=sp; typ="stop"; break
    if xp is None: xp=o[i+nb]; j=i+nb
    else: j=j+1
    tx=t[j] if typ=="time" else t[j-1]
    gross=side*(xp/e-1)
    fm=(F.calc_time.values>t[i])&(F.calc_time.values<=(tx if typ=="time" else t[j-1]+M5))
    fund_usd=0.0; nf=0
    for ct,r in zip(F.calc_time.values[fm],F.last_funding_rate.values[fm]):
        k=np.searchsorted(MK.t,ct-ct%M5); mk=MK.o[k] if k<len(MK.t) and MK.t[k]==ct-ct%M5 else np.nan
        if np.isnan(mk): return None,"data_gap"  # MISSING-DATA RULE (r4): skip, no imputation
        fund_usd+=-side*q*mk*r; nf+=1
    exitN=N*xp/e; pnl_g=q*side*(xp-e)
    res=dict(entry_ms=int(t[i]),exit_ms=int(tx),side=int(side),entry=e,exit=xp,qty=round(q,3),notional=N,exit_type=typ,
             gap_beyond_stop=gap,gross_pct=gross,funding_usd=fund_usd,n_funding=nf)
    for nm,cst in (("base",BASE),("stress",STRESS)):
        cu=cst/2*(N+exitN); pnl=pnl_g-cu+fund_usd; res[f"pnl_{nm}_usd"]=pnl; res[f"net_{nm}_pct"]=pnl/N
    return res,"ok"
def entry_ok(t,H):
    tod=t%DAY; lim=(19*60+55)*60000 if H==4*H1 else (22*60+55)*60000
    return tod<=lim
def run(K,F,MK,sig,H):
    tr=[];sk={"size_skip":0,"data_gap":0,"in_position":0}; nsig=0; busy=-1
    for i in np.where(sig!=0)[0]:
        if not entry_ok(K.t[i],H): continue
        nsig+=1
        if K.t[i]<busy: sk["in_position"]+=1; continue
        r,why=trade(K,F,MK,i,int(sig[i]),H)
        if r is None: sk[why]+=1; continue
        tr.append(r); busy=r["exit_ms"]
    return pd.DataFrame(tr),sk,nsig
def boot(x,seed=53,B=10000,blk=24):
    rng=np.random.default_rng(seed); n=len(x); x=np.asarray(x); b=min(blk,n)
    nb=math.ceil(n/b); st=rng.integers(0,n-b+1,size=(B,nb))
    idx=(st[:,:,None]+np.arange(b)).reshape(B,-1)[:,:n]; bm=x[idx].mean(1)
    p=float(((bm-x.mean())>=x.mean()).mean()); ci=[float(np.percentile(bm,2.5)),float(np.percentile(bm,97.5))]
    return p,ci
def holm(ps):
    k=sorted(ps,key=lambda a:a[1]); m=len(k); out={}; run=0
    for r,(n,p) in enumerate(k): run=max(run,min(1,(m-r)*p)); out[n]=run
    return out
class Arr: pass
def arr(K):
    a=Arr(); a.t=K.open_time.values.astype("int64"); a.o=K.open.values.astype(float); a.h=K.high.values.astype(float)
    a.l=K.low.values.astype(float); a.c=K.close.values.astype(float); return a
def main():
    R={"prereg_sha256":hashlib.sha256(open(PRE,"rb").read()).hexdigest()}
    if R["prereg_sha256"]!=PSHA: raise SystemExit("PREREG SHA MISMATCH - abort")
    try:
        MT,chk,mdups,mfails=load_metrics()
        R["metrics_file_check"]=dict(files=len(chk),dups_dropped_total=mdups,dups_per_file={c["file"]:c["dups_dropped"] for c in chk if c["dups_dropped"]})
        # MISSING-DATA RULE (r4): excluded days = >5% rows missing or file absent
        have={c["file"][-14:-4] for c in chk}; alld=[str(d.date()) for d in pd.date_range("2021-12-01","2026-09-30")]
        EXCL=set(mfails)|{d for d in alld if d not in have}
        oosdays=pd.date_range("2024-07-01","2026-09-30")
        miss=[str(d.date()) for d in oosdays if str(d.date()) in EXCL]
        R["excluded_days"]=dict(IS=sorted(d for d in EXCL if d<"2024-07-01"),OOS=sorted(d for d in EXCL if d>="2024-07-01"))
        allg=np.arange(ms(pd.Timestamp("2024-07-01",tz="UTC")),END,M5); rowmiss=int((~np.isin(allg,MT.ts.values)).sum())
        R["metrics_gaps"]=dict(oos_days=len(oosdays),missing_days=len(miss),pct=len(miss)/len(oosdays),missing_5m_rows_oos=rowmiss)
        if len(miss)/len(oosdays)>0.05: raise Blocked("metrics gaps >5% OOS days")
        K,ku,kd=load_klines("klines_5m"); MKd,mu,_=load_klines("markPriceKlines_5m"); P,pu,_=load_klines("premiumIndexKlines_1h")
        F,fu,fbad,fbadl=load_funding()
        R["units"]={"klines_5m":ku,"markPrice_5m":mu,"premiumIndex_1h":pu,"funding":fu}
        R["funding_interval_check"]=dict(rows=len(F),mismatches=fbad,examples=fbadl,intervals=sorted(map(int,F.funding_interval_hours.unique())))
        if fbad: raise Blocked("funding_interval_hours inconsistent with calc_time spacing")
        b=K[(K.open_time>=ms(pd.Timestamp("2024-12-31 23:00",tz="UTC")))&(K.open_time<=ms(pd.Timestamp("2025-01-01 01:00",tz="UTC")))]
        R["boundary_2024_12_2025_01"]=dict(bars=len(b),contiguous=bool((np.diff(b.open_time)==M5).all() and len(b)==25))
        if not R["boundary_2024_12_2025_01"]["contiguous"]: raise Blocked("boundary test fail")
        gp=np.diff(K.open_time.values); R["kline_gaps"]=[(int(K.open_time.values[i]),int(gp[i]//M5-1)) for i in np.where(gp!=M5)[0]]
        R["kline_dups_dropped"]=kd
    except Blocked as e:
        R["label"]="DATA BLOCKED"; R["blocked_reason"]=str(e); json.dump(R,open(ROOT+"/results.json","w"),indent=1,default=str); print("DATA BLOCKED",e); return
    X=build(K,F,P,MT,1)
    EL,EXD,MISS=eligible(X,EXCL)
    R["skipped_decisions_missing_data"]={per:int(MISS[(X.t>=a)&(X.t<b)].sum()) for per,(a,b) in (("IS",(ms(IS0),ms(IS1))),("OOS",(ms(IS1),END)))}
    R["decisions_on_excluded_days"]={per:int(EXD[(X.t>=a)&(X.t<b)].sum()) for per,(a,b) in (("IS",(ms(IS0),ms(IS1))),("OOS",(ms(IS1),END)))}
    # LOCK thresholds from IS only, written before any OOS trade evaluation
    T=thresholds(X,EL); json.dump(T,open(ROOT+"/thresholds_locked.json","w"),indent=1)
    R["thresholds_IS"]=T; R["thresholds_sha256"]=hashlib.sha256(open(ROOT+"/thresholds_locked.json","rb").read()).hexdigest()
    sig=np.where(EL,signals(X,T),0); A=arr(K); MKa=arr(MKd)
    OOS0=ms(IS1); R["holds"]={}; alltr=[]
    for H,hn in ((H1,"1h"),(4*H1,"4h")):
        tr,sk,nsig=run(A,F,MKa,sig,H); tr["hold"]=hn; alltr.append(tr)
        res={}
        for per,(a0,a1) in (("IS",(ms(IS0),OOS0)),("OOS",(OOS0,END))):
            s=tr[(tr.entry_ms>=a0)&(tr.entry_ms<a1)]
            nsg=int(((sig!=0)&(A.t>=a0)&(A.t<a1)&np.array([entry_ok(x,H) for x in A.t])).sum())
            d=dict(n=len(s),gross_mean=float(s.gross_pct.mean()) if len(s) else None)
            for c in ("base","stress"):
                if len(s): d[f"net_{c}_mean"]=float(s[f"net_{c}_pct"].mean()); d[f"net_{c}_sd"]=float(s[f"net_{c}_pct"].std())
            if len(s):
                d["funding_usd_sum"]=float(s.funding_usd.sum()); d["funding_usd_mean"]=float(s.funding_usd.mean()); d["n_with_funding"]=int((s.n_funding>0).sum())
                d["exits"]=s.exit_type.value_counts().to_dict(); d["sides"]=s.side.value_counts().to_dict()
                d["per_side_stress_mean"]={int(k):float(v) for k,v in s.groupby("side").net_stress_pct.mean().items()}
                d["worst_stress_usd"]=float(s.pnl_stress_usd.min())
                d["breaches_gt_0.50"]=s[s.pnl_stress_usd<-0.50][["entry_ms","side","pnl_stress_usd","funding_usd","exit_type"]].to_dict("records")
                d["gap_gt_1.5pct"]=s[s.gap_beyond_stop>0.015][["entry_ms","side","gap_beyond_stop","pnl_stress_usd"]].to_dict("records")
                d["max_gap_beyond_stop"]=float(s.gap_beyond_stop.max())
            if len(s)>=2:
                for c in ("base","stress"):
                    p,ci=boot(s[f"net_{c}_pct"].values); d[f"p_{c}"]=p; d[f"ci95_{c}"]=ci
            res[per]=d
        res["signals_total_in_window"]=nsig; res["skips"]=sk
        res["skip_rate_size"]=sk["size_skip"]/max(1,nsig-sk["in_position"]); res["skip_rate_all_excl_in_position"]=(sk["size_skip"]+sk["data_gap"])/max(1,nsig-sk["in_position"])
        R["holds"][hn]=res
    TR=pd.concat(alltr); TR.to_csv(ROOT+"/trades.csv",index=False)
    # random baseline (OOS), seeds 0..999
    for H,hn in ((H1,"1h"),(4*H1,"4h")):
        o=R["holds"][hn]["OOS"]; n=o["n"]
        if n<2: R["holds"][hn]["baseline"]=None; continue
        sides=TR[(TR.hold==hn)&(TR.entry_ms>=OOS0)].side.values
        cand=np.where((A.t>=OOS0)&(A.t<END)&EL&np.array([entry_ok(x,H) for x in A.t]))[0]
        cache={}; means=[]
        for sd in range(1000):
            rng=np.random.default_rng(sd); sds=rng.permutation(sides); picks=[]; busy=-1
            pool=np.sort(rng.choice(cand,size=min(len(cand),n*40),replace=False))
            got=[]
            for i in pool:
                if len(got)==n: break
                if A.t[i]<busy: continue
                sdv=int(sds[len(got)]); key=(i,sdv)
                if key not in cache: cache[key]=trade(A,F,MKa,i,sdv,H)[0]
                r=cache[key]
                if r is None: continue
                got.append(r["net_stress_pct"]); busy=r["exit_ms"]
            means.append(np.mean(got))
        means=np.array(means)
        R["holds"][hn]["baseline"]=dict(p95=float(np.percentile(means,95)),mean=float(means.mean()),strategy_pct=float((means<o["net_stress_mean"]).mean()*100))
    # no-lookahead perturbation: inputs one more bar later
    X2=build(K,F,P,MT,2); sig2=np.where(eligible(X2,EXCL)[0],signals(X2,T),0); R["perturb_plus1"]={}
    for H,hn in ((H1,"1h"),(4*H1,"4h")):
        tr2,_,_=run(A,F,MKa,sig2,H); s2=tr2[tr2.entry_ms>=OOS0] if len(tr2) else tr2
        base=R["holds"][hn]["OOS"].get("net_stress_mean")
        m2=float(s2.net_stress_pct.mean()) if len(s2) else None
        R["perturb_plus1"][hn]=dict(n=len(s2),net_stress_mean=m2,material_improvement=(m2 is not None and base is not None and m2>base+0.0005))
    # truncation test: decisions before cut identical when data truncated at cut
    R["truncation"]={}
    for cut in ("2025-01-01","2026-01-01"):
        c=ms(pd.Timestamp(cut,tz="UTC")); Xc=build(K[K.open_time<c],F[F.calc_time<c],P[P.open_time<c],MT[MT.ts<c],1)
        s1=sig[A.t<c]; sc=np.where(eligible(Xc,EXCL)[0],signals(Xc,T),0); R["truncation"][cut]=bool(np.array_equal(s1[:len(sc)],sc) and len(sc)==len(s1))
    # Holm family
    fam=json.load(open(ROOT+"/family_pvalues.json"))
    ps=[(f["id"],f["p_used"]) for f in fam]+[("T-053r3_1h",R["holds"]["1h"]["OOS"].get("p_stress",1.0)),("T-053r3_4h",R["holds"]["4h"]["OOS"].get("p_stress",1.0))]
    R["holm_full_family"]=dict(m=len(ps),adj=holm(ps))
    R["holm_m9_prereg"]="m=9 per prereg counter; family list has m=%d entries; the larger (conservative) m is binding"%len(ps)
    json.dump(R,open(ROOT+"/results.json","w"),indent=1,default=str); print(json.dumps(R["holds"],default=str)[:3000])
if __name__=="__main__": main()
