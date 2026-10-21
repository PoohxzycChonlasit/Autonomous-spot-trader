# T-055 Candidate A v3 run, per prereg_A_v3.md sha256 0a9775af...4e3d. Vision data only; nothing after 2026-09-30.
# Phase order is enforced in code: IS-only load -> thresholds_locked.json written + sha logged -> OOS load (guard below).
import zipfile,io,glob,json,hashlib,os,csv,math,datetime as dt,time,sys
import numpy as np, pandas as pd
ROOT=os.path.dirname(os.path.abspath(__file__)); ART=os.path.abspath(ROOT+"/..")
PRE=ART+"/prereg_A_v3.md"; PSHA="0a9775af156da75e616ad7223161d331eb40af659c0163e341ad0afb33284e3d"
ETHD=os.path.abspath(ROOT+"/../../T-053/run_r3/data")+"/"; R3MAN=os.path.abspath(ROOT+"/../../T-053/run_r3/data_manifest.csv")
BTCD=ROOT+"/data_btc/"; AGG=ROOT+"/agg/"
FAM=os.path.abspath(ROOT+"/../../T-053/run_r4/family_pvalues.json"); R4RES=os.path.abspath(ROOT+"/../../T-053/run_r4/results.json")
M5=300_000; H1=3_600_000; DAY=86_400_000; MIN=60_000
def ms(s): return int(pd.Timestamp(s,tz="UTC").value//1_000_000)
T0=ms("2021-12-01"); IS1=ms("2024-07-01"); END=ms("2026-10-01")
STOP=0.010; GAPX=0.004; BASE=0.002; STRESS=0.004; STEP=0.001; NMIN=20.0; NMAX=25.6; SIZEBUF=0.0095
XGRID=(70,80,90); ZGRID=(0.5,1.0); SEED=55
class Blocked(Exception): pass
LOG=open(ROOT+"/run.log","a")
def log(*a):
    s=time.strftime("%Y-%m-%d %H:%M:%S %Z")+" | "+" ".join(str(x) for x in a); print(s,flush=True); LOG.write(s+"\n"); LOG.flush()
OOS_UNLOCKED=False   # set True only after thresholds_locked.json is written and its sha logged
def guard(hi):
    if hi>IS1 and not OOS_UNLOCKED: raise RuntimeError("PIT GUARD: attempted OOS load before thresholds locked")
# ---------------- loaders (month/day filtered BEFORE the file is opened) ----------------
def unit(col,name):
    dg=np.unique(col.astype("int64").astype(str).str.len().values)
    if len(dg)!=1 or dg[0] not in (13,16): raise Blocked(f"unit detect fail {name} digits={dg}")
    return col.astype("int64")//(1000 if dg[0]==16 else 1), int(dg[0])
def months(hi):
    out=[]; y,m=2021,12
    while ms(f"{y}-{m:02d}-01")<hi: out.append(f"{y}-{m:02d}"); m+=1; y,m=(y+1,1) if m==13 else (y,m)
    return out
def rdz(p,header):
    z=zipfile.ZipFile(p); b=z.read(z.namelist()[0]); return pd.read_csv(io.BytesIO(b),header=header)
KC=["open_time","open","high","low","close","volume","close_time","quote_volume","count","taker_buy_volume","taker_buy_quote_volume","ignore"]
def load_kl(sym,kind,hi,units):
    guard(hi); D=ETHD if sym=="ETHUSDT" else BTCD; out=[]
    for ym in months(hi):
        p=f"{D}{kind}__{sym}-5m-{ym}.zip"
        if not os.path.exists(p): raise Blocked("missing monthly "+p)
        z=zipfile.ZipFile(p); b=z.read(z.namelist()[0]); hdr=0 if b[:1].isalpha() else None
        f=pd.read_csv(io.BytesIO(b),header=hdr)
        if hdr is None:
            if f.shape[1]!=12: raise Blocked("kline layout "+p)
            f.columns=KC
        f["open_time"],u=unit(f["open_time"],p); units[os.path.basename(p)]=u; out.append(f[["open_time","open","high","low","close","volume"]])
    k=pd.concat(out).sort_values("open_time"); nd=int(k.duplicated("open_time").sum()); k=k.drop_duplicates("open_time")
    return k[(k.open_time>=T0)&(k.open_time<hi)].reset_index(drop=True),nd
def load_fund(sym,hi,units):
    guard(hi); D=ETHD if sym=="ETHUSDT" else BTCD; out=[]
    for ym in months(hi):
        p=f"{D}fundingRate__{sym}-fundingRate-{ym}.zip"; f=rdz(p,0)
        if list(f.columns)!=["calc_time","funding_interval_hours","last_funding_rate"] or f.isna().any().any(): raise Blocked("funding layout "+p)
        f["calc_time"],u=unit(f["calc_time"],p); units[os.path.basename(p)]=u; out.append(f)
    f=pd.concat(out).sort_values("calc_time").drop_duplicates("calc_time"); f=f[f.calc_time<hi].reset_index(drop=True)
    d=np.diff(f.calc_time.values); bad=int((np.abs(d-f.funding_interval_hours.values[1:]*H1)>MIN).sum())
    return f,bad
def load_agg(sym,hi):
    guard(hi); n=(hi-T0)//M5; A={k:np.full(n,np.nan) for k in ("buy","sell","gaps")}; meta=[]; prev_lt=None; prev_ok=False
    for d in pd.date_range("2021-12-01",pd.Timestamp(hi,unit="ms")-pd.Timedelta(days=1)):
        ds=str(d.date()); mp=f"{AGG}{sym}_{ds}.json"
        if not os.path.exists(mp): raise Blocked("agg meta missing (fetch incomplete) "+mp)
        m=json.load(open(mp)); meta.append(m)
        if m["status"]=="UNIT_FAIL" or m["status"]=="IBM_PARSE_FAIL": raise Blocked(f"aggTrades {m['status']} {ds}")
        if m["status"]!="OK": prev_ok=False; continue
        z=np.load(f"{AGG}{sym}_{ds}.npz"); o=(ms(ds)-T0)//M5
        g=z["gaps"].astype(float).copy()
        bnd=int(prev_ok and z["first_row_ftid"][0]!=prev_lt+1); m["boundary_gap"]=bnd
        g[0]+=bnd; emp=z["cnt"]==0
        A["buy"][o:o+288]=np.where(emp,np.nan,z["buy"]); A["sell"][o:o+288]=np.where(emp,np.nan,z["sell"]); A["gaps"][o:o+288]=g
        prev_lt=int(z["last_row_ltid"][0]); prev_ok=True
    return A,meta
# ---------------- features ----------------
def grid_klines(k,hi):
    n=(hi-T0)//M5; G={c:np.full(n,np.nan) for c in ("o","h","l","c","v")}
    ii=((k.open_time.values-T0)//M5).astype(int); okm=(k.open_time.values-T0)%M5==0; ii=ii[okm]
    for c,s in (("o","open"),("h","high"),("l","low"),("c","close"),("v","volume")): G[c][ii]=k[s].values[okm].astype(float)
    G["t"]=T0+np.arange(n,dtype=np.int64)*M5; return G
def features(G,A):
    n=len(G["t"]); o,h,l,c,v=G["o"],G["h"],G["l"],G["c"],G["v"]
    tp=(h+l+c)/3; nd=n//288
    vw=(np.cumsum((tp*v).reshape(nd,288),1)/np.cumsum(v.reshape(nd,288),1)).reshape(-1)  # NaN propagates within day
    pc=np.r_[np.nan,c[:-1]]; tr=np.nanmax(np.vstack([h-l,np.abs(h-pc),np.abs(l-pc)]),0); tr[np.isnan(h)|np.isnan(l)|np.isnan(pc)]=np.nan
    atr=pd.Series(tr).rolling(14,min_periods=14).mean().values
    nh=n//12; hc=c.reshape(nh,12); hcl=np.where(np.isnan(hc).any(1),np.nan,hc[:,-1])
    ema=np.full(nh,np.nan); a=2/51; run=None; cntv=0
    for k in range(nh):
        x=hcl[k]
        if np.isnan(x): run=None; cntv=0; continue
        run=x if run is None else a*x+(1-a)*run; cntv+=1
        if cntv>=50: ema[k]=run
    sl_h=np.full(nh,np.nan); sl_h[6:]=ema[6:]/ema[:-6]-1
    hidx=(G["t"]-T0)//H1-1; slope=np.where(hidx>=0,sl_h[np.clip(hidx,0,None)],np.nan)  # at decision time t = bar open
    above=(c>vw).astype(float); above[np.isnan(c)|np.isnan(vw)]=np.nan
    cab=pd.Series(above).rolling(12,min_periods=12).sum().values
    delta=A["buy"]-A["sell"]; cvd6=pd.Series(delta).rolling(6,min_periods=6).sum().values
    sd=pd.Series(cvd6).rolling(288,min_periods=288).std().values; z=cvd6/sd
    gap6=pd.Series(A["gaps"]).rolling(6,min_periods=6).sum().values
    sh=lambda x: np.r_[np.nan,x[:-1]]   # value of signal bar s=i-1 at entry index i
    F=dict(t=G["t"],slope=slope,vw=vw,atr=atr,vw_s=sh(vw),atr_s=sh(atr),c_s=sh(c),l_s=sh(l),h_s=sh(h),cab_s=sh(cab),
           delta_s=sh(delta),z_s=sh(z),gap_s=sh(gap6))
    return F
def raw_signals(F,thr,zs=None):
    s=F["slope"]
    lo=(s>thr)&(F["cab_s"]>=6)&(F["l_s"]<=F["vw_s"]+0.25*F["atr_s"])&(F["c_s"]>F["vw_s"])
    sh=(s<-thr)&((12-F["cab_s"])>=6)&(F["h_s"]>=F["vw_s"]-0.25*F["atr_s"])&(F["c_s"]<F["vw_s"])
    if zs is not None:
        lo&=(F["delta_s"]>0)&(F["z_s"]>zs); sh&=(F["delta_s"]<0)&(F["z_s"]<-zs)
    return np.where(lo,1,np.where(sh,-1,0))
A0_INPUTS=("slope","vw_s","atr_s","c_s","l_s","h_s","cab_s","gap_s"); A1_INPUTS=A0_INPUTS+("delta_s","z_s")
def ctx(G,F,fund,excl_days,mark):
    t=F["t"]; tod=t%DAY; C=dict(G=G,F=F)
    C["inhours"]=(tod>=H1)&(tod<=(22*60+55)*MIN)
    ct=fund.calc_time.values; k=np.searchsorted(ct,t); near=np.zeros(len(t),bool)
    for kk in (k-1,k):
        okk=(kk>=0)&(kk<len(ct)); near|=okk&(np.abs(ct[np.clip(kk,0,len(ct)-1)]-t)<=10*MIN)
    C["near_fund"]=near
    day=(t-T0)//DAY; C["excl"]=np.isin(day,np.array(sorted(excl_days),dtype=np.int64))
    C["miss0"]=np.zeros(len(t),bool); C["miss1"]=np.zeros(len(t),bool)
    for c_ in A0_INPUTS: C["miss0"]|=np.isnan(F[c_])
    C["miss1"]=C["miss0"].copy()
    for c_ in ("delta_s","z_s"): C["miss1"]|=np.isnan(F[c_])
    C["gap"]=F["gap_s"]>0; C["fund"]=fund; C["mark"]=mark; return C
# ---------------- trade simulation ----------------
def size(e):
    q=math.ceil(round(NMIN/e/STEP,9))*STEP; q=round(q,3); N=q*e
    return (None,N) if (N>NMAX+1e-9 or N*(STOP+SIZEBUF)>0.50+1e-9) else (q,N)
def sim(C,i,side,thr,opt=None,qN=None):
    opt=opt or {}; G=C["G"]; F=C["F"]; o,h,l,c=G["o"],G["h"],G["l"],G["c"]; t=G["t"]; nb=12
    if i+nb>=len(t) or np.isnan(o[i:i+nb+1]).any() or np.isnan(h[i:i+nb]).any() or np.isnan(l[i:i+nb]).any() or np.isnan(c[i:i+nb]).any(): return None,"data_gap"
    e=o[i]
    if qN is None: q,N=size(e)
    else: q,N=qN
    if q is None: return None,"size_skip"
    sp=e*(1-side*STOP); xp=None; typ=None; gap=0.0; peak=0.0; jx=None
    for j in range(i,i+nb+1):
        last=(j==i+nb)
        if side==1 and o[j]<=sp: xp=o[j]*(1-GAPX); typ="gap_stop"; gap=sp/o[j]-1; jx=j; break
        if side==-1 and o[j]>=sp: xp=o[j]*(1+GAPX); typ="gap_stop"; gap=o[j]/sp-1; jx=j; break
        if last: xp=o[j]; typ="eod" if t[j]%DAY==(23*60+55)*MIN else "time"; jx=j; break

        if side==1 and l[j]<=sp: xp=sp; typ="stop"; jx=j; break
        if side==-1 and h[j]>=sp: xp=sp; typ="stop"; jx=j; break
        # bar j closed without stop: exits evaluated at close, filled at next open (j+1), where gap check happens first
        vw,at=F["vw"][j],F["atr"][j]
        if np.isnan(vw) or np.isnan(at): return None,"data_gap"
        wrong=(c[j]<vw-0.25*at) if side==1 else (c[j]>vw+0.25*at)
        sl=F["slope"][j+1]; lost=not (side*sl>thr) if not np.isnan(sl) else True
        why=None
        if wrong: why="thesis_vwap"
        elif lost: why="regime_lost"
        if opt.get("giveback"):
            fav=side*(c[j]/e-1); peak=max(peak,fav)
            if why is None and peak>=0.005 and fav<=0.5*peak: why="giveback"
        if opt.get("trail"):
            ns=c[j]*(1-side*STOP); sp=max(sp,ns) if side==1 else min(sp,ns)   # only toward profit
        if why:
            j2=j+1
            if side==1 and o[j2]<=sp: xp=o[j2]*(1-GAPX); typ="gap_stop"; gap=sp/o[j2]-1
            elif side==-1 and o[j2]>=sp: xp=o[j2]*(1+GAPX); typ="gap_stop"; gap=o[j2]/sp-1
            else: xp=o[j2]; typ=why
            jx=j2; break
    tx=t[jx] if typ not in ("stop",) else t[jx]+M5   # intrabar stop: flat by bar close at latest
    fund=C["fund"]; ct=fund.calc_time.values; fm=(ct>t[i])&(ct<=tx); fu=0.0; nf=0
    for cc,r in zip(ct[fm],fund.last_funding_rate.values[fm]):
        k=(cc-cc%M5-T0)//M5; mk=C["mark"][k] if 0<=k<len(C["mark"]) else np.nan
        if np.isnan(mk): return None,"missing_mark"
        fu+=-side*q*mk*r; nf+=1
    exN=N*xp/e; pg=q*side*(xp-e)
    res=dict(entry_ms=int(t[i]),exit_ms=int(tx),side=int(side),entry=e,exit=xp,qty=q,notional=N,exit_type=typ,gap_beyond_stop=gap,
             gross_pct=side*(xp/e-1),gross_usd=pg,funding_usd=fu,n_funding=nf,i=int(i))
    for nm,cs in (("base",BASE),("stress",STRESS)):
        p=pg-cs/2*(N+exN)+fu; res[f"pnl_{nm}_usd"]=p; res[f"net_{nm}_pct"]=p/N
    return res,"ok"

def run(C,sig,thr,miss,lo,hi,shift=0,opt=None,sizer=None):
    t=C["F"]["t"]; tr=[]; sk=dict(in_position=0,excluded_day=0,funding_window=0,trade_id_gap=0,size_skip=0,data_gap=0,missing_mark=0,missing_inputs=0)
    nsig=0; busy=-1; eq=100.0; hw=100.0
    idx=np.where(sig!=0)[0]+shift
    for i in idx:
        if i>=len(t) or not (lo<=t[i]<hi) or not C["inhours"][i]: continue
        sd=int(sig[i-shift]); nsig+=1
        if t[i]<busy: sk["in_position"]+=1; continue
        if C["excl"][i]: sk["excluded_day"]+=1; continue
        if miss[i]: sk["missing_inputs"]+=1; continue
        if C["near_fund"][i]: sk["funding_window"]+=1; continue
        if C["gap"][i]: sk["trade_id_gap"]+=1; continue
        qN=None
        if sizer: 
            qN=sizer(C,i,eq,hw)
            if qN[0] is None: sk["size_skip"]+=1; continue
        r,why=sim(C,i,sd,thr,opt,qN)
        if r is None: sk[why]+=1; continue
        tr.append(r); busy=r["exit_ms"]; eq+=r["pnl_stress_usd"]; hw=max(hw,eq)
    return pd.DataFrame(tr),sk,nsig
# ---------------- stats ----------------
def boot(x,seed=SEED,B=10000,blk=24):
    x=np.asarray(x,float); n=len(x); b=min(blk,n); rng=np.random.default_rng(seed); nb=math.ceil(n/b)
    st=rng.integers(0,n-b+1,size=(B,nb)); idx=(st[:,:,None]+np.arange(b)).reshape(B,-1)[:,:n]; bm=x[idx].mean(1)
    return float(((bm-x.mean())>=x.mean()).mean()),[float(np.percentile(bm,2.5)),float(np.percentile(bm,97.5))]
def holm(ps):
    k=sorted(ps,key=lambda a:a[1]); m=len(k); out={}; r_=0
    for r,(n,p) in enumerate(k): r_=max(r_,min(1,(m-r)*p)); out[n]=r_
    return out
def summ(s,lo,hi):
    s=s[(s.entry_ms>=lo)&(s.entry_ms<hi)] if len(s) else s
    d=dict(n=int(len(s)))
    if not len(s): return d
    w=s[s.pnl_stress_usd>0]; L=s[s.pnl_stress_usd<=0]
    eqc=100+s.pnl_stress_usd.cumsum().values; dd=float((np.maximum.accumulate(np.r_[100,eqc])-np.r_[100,eqc]).max())
    d.update(gross_mean_pct=float(s.gross_pct.mean()*100),net_base_mean_pct=float(s.net_base_pct.mean()*100),net_stress_mean_pct=float(s.net_stress_pct.mean()*100),
        net_base_usd=float(s.pnl_base_usd.sum()),net_stress_usd=float(s.pnl_stress_usd.sum()),net_stress_usd_mean=float(s.pnl_stress_usd.mean()),
        funding_usd=float(s.funding_usd.sum()),win_rate=float((s.pnl_stress_usd>0).mean()),avg_win_usd=float(w.pnl_stress_usd.mean()) if len(w) else None,
        avg_loss_usd=float(L.pnl_stress_usd.mean()) if len(L) else None,pf=float(w.pnl_stress_usd.sum()/-L.pnl_stress_usd.sum()) if len(L) and L.pnl_stress_usd.sum()<0 else None,
        maxdd_usd=dd,maxdd_pct_of_100=dd,worst_trade_usd=float(s.pnl_stress_usd.min()),sum_gains_usd=float(w.pnl_stress_usd.sum()),
        breaches_gt_050=int((s.pnl_stress_usd<-0.50).sum()),exits=s.exit_type.value_counts().to_dict(),
        per_side={("LONG(trend-up)" if k==1 else "SHORT(trend-down)"):dict(n=int(len(g)),net_stress_mean_pct=float(g.net_stress_pct.mean()*100)) for k,g in s.groupby("side")},
        gaps_gt_1_5pct=s[s.gap_beyond_stop>0.015][["entry_ms","side","gap_beyond_stop","pnl_stress_usd"]].to_dict("records"),
        gap_stops=s[s.exit_type=="gap_stop"][["entry_ms","side","gap_beyond_stop","pnl_stress_usd"]].to_dict("records"),
        max_gap_beyond_stop=float(s.gap_beyond_stop.max()))
    if len(s)>=2:
        for c in ("base","stress"): p,ci=boot(s[f"net_{c}_pct"].values); d[f"p_{c}"]=p; d[f"ci95_{c}_pct"]=[x*100 for x in ci]
    return d
QS=[("2024Q3","2024-07-01","2024-10-01"),("2024Q4","2024-10-01","2025-01-01"),("2025Q1","2025-01-01","2025-04-01"),("2025Q2","2025-04-01","2025-07-01"),
    ("2025Q3","2025-07-01","2025-10-01"),("2025Q4","2025-10-01","2026-01-01"),("2026Q1","2026-01-01","2026-04-01"),("2026Q2","2026-04-01","2026-07-01"),("2026Q3","2026-07-01","2026-10-01")]
def folds(s):
    out={}
    for q,a,b in QS:
        x=s[(s.entry_ms>=ms(a))&(s.entry_ms<ms(b))] if len(s) else s
        out[q]=dict(n=int(len(x)),net_stress_mean_pct=float(x.net_stress_pct.mean()*100) if len(x) else None,net_stress_usd=float(x.pnl_stress_usd.sum()) if len(x) else 0.0)
    return out
def months_loss(s):
    if not len(s): return {}
    m=pd.to_datetime(s.entry_ms,unit="ms",utc=True).dt.strftime("%Y-%m"); g=s.groupby(m).pnl_stress_usd.sum()
    return {k:float(v) for k,v in g.items() if v<0}
# ---------------- phase driver ----------------
def load_all(sym,hi,R,tag):
    u={}; K,kd=load_kl(sym,"klines_5m",hi,u); MK,_=load_kl(sym,"markPriceKlines_5m",hi,u); FU,fbad=load_fund(sym,hi,u); A,meta=load_agg(sym,hi)
    if fbad: raise Blocked(f"{sym} funding interval mismatch {fbad}")
    G=grid_klines(K,hi); Mg=grid_klines(MK,hi)["o"]
    nd=(hi-T0)//DAY; miss_rows=np.isnan(G["o"]).reshape(nd,288).sum(1)
    agg_ok=np.array([m["status"]=="OK" for m in meta])
    excl={d for d in range(nd) if miss_rows[d]>14 or not agg_ok[d]}
    R.setdefault("units",{})[f"{sym}_{tag}"]=dict(u)  # per-file digits
    R.setdefault("kline_dups_dropped",{})[f"{sym}_{tag}"]=kd
    return G,Mg,FU,A,meta,excl,miss_rows
def choose(C,F,lo,hi,sym,sized=True):
    """IS threshold choice by IS mean net at stress. thr from percentile of |slope| over IS eligible decisions (in hours, inputs present, not excluded)."""
    t=F["t"]; m=(t>=lo)&(t<hi)&C["inhours"]&~C["excl"]&~C["miss0"]; a=np.abs(F["slope"][m]); out={}; best0=best1=None
    sizer=None if sized else (lambda C_,i,eq,hw:(round(NMAX/C_["G"]["o"][i],12),NMAX))
    for X in XGRID:
        thr=float(np.percentile(a,X)); s0=raw_signals(F,thr); tr,sk,ns=run(C,s0,thr,C["miss0"],lo,hi,sizer=sizer)
        mu=float(tr.net_stress_pct.mean()) if len(tr) else None; out[f"A0_p{X}"]=dict(thr=thr,n=len(tr),is_mean_stress_pct=None if mu is None else mu*100)
        if mu is not None and (best0 is None or mu>best0[0]): best0=(mu,X,thr)
        for zs in ZGRID:
            s1=raw_signals(F,thr,zs); tr,sk,ns=run(C,s1,thr,C["miss1"],lo,hi,sizer=sizer)
            mu=float(tr.net_stress_pct.mean()) if len(tr) else None; out[f"A1_p{X}_z{zs}"]=dict(thr=thr,n=len(tr),is_mean_stress_pct=None if mu is None else mu*100)
            if mu is not None and (best1 is None or mu>best1[0]): best1=(mu,X,thr,zs)
    return out,best0,best1
def main():
    global OOS_UNLOCKED
    log("=== T-055 v3 run start ===")
    sha=hashlib.sha256(open(PRE,"rb").read()).hexdigest(); log("prereg sha256",sha)
    if sha!=PSHA: log("PREREG SHA MISMATCH - abort"); raise SystemExit(2)
    R=dict(prereg_sha256=sha,pit="PIT_UNVERIFIED (label capped at PROVISIONAL)")
    try:
        # ---------- PHASE 1: IS only ----------
        log("PHASE IS: loading data with timestamps < 2024-07-01 only (OOS months/days not opened)")
        IS={}
        for sym in ("ETHUSDT","BTCUSDT"):
            G,Mg,FU,A,meta,excl,mr=load_all(sym,IS1,R,"IS"); F=features(G,A); C=ctx(G,F,FU,excl,Mg); IS[sym]=(G,F,C,excl)
            R.setdefault("excluded_days_IS",{})[sym]=[str(dt.date(2021,12,1)+dt.timedelta(int(d))) for d in sorted(excl)]
        T={}
        g,b0,b1=choose(IS["ETHUSDT"][2],IS["ETHUSDT"][1],T0,IS1,"ETHUSDT")
        T["ETHUSDT"]=dict(grid_IS=g,A0=dict(X=b0[1],slope_thr=b0[2]),A1=dict(X=b1[1],slope_thr=b1[2],z_star=b1[3]))
        gb,c0,c1=choose(IS["BTCUSDT"][2],IS["BTCUSDT"][1],T0,IS1,"BTCUSDT",sized=False)
        T["BTCUSDT_research_unsized"]=dict(note="BTC INFEASIBLE; thresholds chosen on IS with nominal $25.6 notional ignoring 0.001 step (research only)",grid_IS=gb,
            A0=dict(X=c0[1],slope_thr=c0[2]) if c0 else None,A1=dict(X=c1[1],slope_thr=c1[2],z_star=c1[3]) if c1 else None)
        T["selection_rule"]="max IS mean net at 0.40% stress; X grid {70,80,90} pct of |EMA50(1h) 6-bar rel. slope| on IS eligible decisions; z* grid {0.5,1.0}"
        json.dump(T,open(ROOT+"/thresholds_locked.json","w"),indent=1,default=float)
        tsha=hashlib.sha256(open(ROOT+"/thresholds_locked.json","rb").read()).hexdigest()
        log("thresholds_locked.json WRITTEN sha256",tsha,"mtime_ns",os.stat(ROOT+"/thresholds_locked.json").st_mtime_ns)
        R["thresholds_sha256"]=tsha; R["thresholds"]=T; del IS
        OOS_UNLOCKED=True
        # ---------- PHASE 2: full load incl. OOS ----------
        log("PHASE OOS: OOS load begins now (first read of any file dated >= 2024-07-01)")
        FULL={}
        for sym in ("ETHUSDT","BTCUSDT"):
            G,Mg,FU,A,meta,excl,mr=load_all(sym,END,R,"FULL"); F=features(G,A); C=ctx(G,F,FU,excl,Mg); FULL[sym]=(G,F,C,excl,A,meta,mr,FU)
        log("OOS data loaded")
        # ---------- integrity ----------
        G,F,C,excl,A,meta,mr,FU=FULL["ETHUSDT"]; nd=(END-T0)//DAY
        oos_d0=(IS1-T0)//DAY; ex_oos=sorted(d for d in excl if d>=oos_d0)
        R["excluded_days"]={s:dict(IS=[str(dt.date(2021,12,1)+dt.timedelta(int(d))) for d in sorted(FULL[s][3]) if d<oos_d0],
                              OOS=[str(dt.date(2021,12,1)+dt.timedelta(int(d))) for d in sorted(FULL[s][3]) if d>=oos_d0]) for s in FULL}
        R["oos_days"]=int(nd-oos_d0)
        b=G["t"][(G["t"]>=ms("2024-12-31 23:00"))&(G["t"]<=ms("2025-01-01 01:00"))]; bi=((b-T0)//M5)
        R["boundary_2024_12_2025_01"]=dict(bars=int(len(bi)),contiguous=bool(len(bi)==25 and not np.isnan(G["o"][bi]).any()),agg_present=bool(not np.isnan(A["buy"][bi]).any()))
        if not R["boundary_2024_12_2025_01"]["contiguous"]: raise Blocked("boundary 2024-12/2025-01 not contiguous")
        if len(ex_oos)>41: raise Blocked(f"excluded OOS days {len(ex_oos)} > 41")
        with open(ROOT+"/gap_counts.csv","w",newline="") as fh:
            w=csv.writer(fh); w.writerow(["symbol","day","period","agg_status","rows","trade_id_gaps_within_day","boundary_gap_from_prev_day","agg_id_gaps","agg_id_dups","out_of_day_rows","empty_5m_bars","kline_missing_5m_rows","excluded"])
            for s in FULL:
                for d,m in enumerate(FULL[s][5]):
                    w.writerow([s,m["day"],"IS" if d<oos_d0 else "OOS",m["status"],m.get("rows"),m.get("trade_id_gaps"),m.get("boundary_gap"),m.get("agg_id_gaps"),m.get("agg_id_dups"),m.get("out_of_day_rows"),m.get("empty_bars"),int(FULL[s][6][d]),int(d in FULL[s][3])])
        gs={}
        for s in FULL:
            ms_=FULL[s][5]; gs[s]={per:dict(days=sum(1 for d,_ in enumerate(ms_) if (d<oos_d0)==(per=="IS")),days_with_tid_gaps=sum(1 for d,m in enumerate(ms_) if (d<oos_d0)==(per=="IS") and (m.get("trade_id_gaps") or 0)+(m.get("boundary_gap") or 0)>0),
                   tid_gaps=sum((m.get("trade_id_gaps") or 0)+(m.get("boundary_gap") or 0) for d,m in enumerate(ms_) if (d<oos_d0)==(per=="IS")),
                   agg_id_gaps=sum(m.get("agg_id_gaps") or 0 for d,m in enumerate(ms_) if (d<oos_d0)==(per=="IS")),
                   status={st:sum(1 for d,m in enumerate(ms_) if (d<oos_d0)==(per=="IS") and m["status"]==st) for st in set(m["status"] for m in ms_)}) for per in ("IS","OOS")}
        R["gap_summary"]=gs
        oo=(G["t"]>=IS1)&C["inhours"]
        R["decisions_OOS_in_hours"]=dict(total=int(oo.sum()),on_excluded_days=int((oo&C["excl"]).sum()),missing_inputs_A0=int((oo&~C["excl"]&C["miss0"]).sum()),missing_inputs_A1=int((oo&~C["excl"]&C["miss1"]).sum()),
            funding_window=int((oo&C["near_fund"]).sum()),trade_id_gap=int((oo&~C["excl"]&C["gap"]).sum()),trade_id_gap_pct=float((oo&~C["excl"]&C["gap"]).sum()/max(1,(oo&~C["excl"]).sum())))
        man=[]; r3={r["file"].split("/")[-1]:r for r in csv.DictReader(open(R3MAN))}
        for ym in months(END):
            for fn in (f"klines_5m__ETHUSDT-5m-{ym}.zip",f"markPriceKlines_5m__ETHUSDT-5m-{ym}.zip",f"fundingRate__ETHUSDT-fundingRate-{ym}.zip"):
                h=hashlib.sha256(open(ETHD+fn,"rb").read()).hexdigest(); rr=r3.get(fn,{})
                man.append(["ETHUSDT",ETHD+fn,rr.get("url"),h,rr.get("vision_checksum"),h==rr.get("vision_checksum"),"reused T-053 run_r3",R["units"]["ETHUSDT_FULL"].get(fn)])
        for rr in csv.DictReader(open(ROOT+"/btc_monthly_manifest.csv")):
            man.append(["BTCUSDT",rr["file"],rr["url"],rr["sha256"],rr["vision_checksum"],rr["checksum_ok"]=="True","fetched v3",R["units"]["BTCUSDT_FULL"].get(os.path.basename(rr["file"]))])
        for s_ in FULL:
            for m in FULL[s_][5]: man.append([s_,"(streamed; raw zip not kept) agg/"+s_+"_"+m["day"]+".npz",m["url"],m.get("sha256",m["status"]),m.get("vision_checksum"),m.get("checksum_ok",False),"aggTrades daily "+m["status"],m.get("ts_digits")])
        with open(ROOT+"/data_manifest.csv","w",newline="") as fh:
            w=csv.writer(fh); w.writerow(["symbol","file","url","sha256","vision_checksum","checksum_ok","source","ts_digits"]); w.writerows(man)
        R["manifest_summary"]=dict(files=len(man),checksum_fail=[m[1] for m in man if not m[5]][:50])
        if any((not m[5]) and m[0]=="ETHUSDT" and "aggTrades" not in m[6] for m in man): raise Blocked("ETH monthly checksum mismatch")
        # ---------- main OOS runs ----------
        T_=T["ETHUSDT"]; th0=T_["A0"]["slope_thr"]; th1=T_["A1"]["slope_thr"]; zs=T_["A1"]["z_star"]
        sig0=raw_signals(F,th0); sig1=raw_signals(F,th1,zs)
        out={}; TR=[]
        for slot,sig,thr,miss in (("A0-1h",sig0,th0,C["miss0"]),("A1-1h",sig1,th1,C["miss1"])):
            tr,sk,ns=run(C,sig,thr,miss,T0,END); tr["slot"]=slot; tr["symbol"]="ETHUSDT"; TR.append(tr)
            _,skI,nsI=run(C,sig,thr,miss,T0,IS1); _,skO,nsO=run(C,sig,thr,miss,IS1,END)
            den=max(1,nsO-skO["in_position"])
            out[slot]=dict(IS=summ(tr,T0,IS1),OOS=summ(tr,IS1,END),folds=folds(tr[tr.entry_ms>=IS1]),losing_months_OOS=months_loss(tr[tr.entry_ms>=IS1]),
                skips_IS=skI,signals_IS=nsI,skips_OOS=skO,signals_OOS=nsO,
                gap_skip_rate_OOS=skO["trade_id_gap"]/den,size_skip_rate_OOS=skO["size_skip"]/den,skip_rate_denominator="OOS signals in entry hours not blocked by an open position")
            out[slot]["folds_positive"]=sum(1 for v in out[slot]["folds"].values() if v["net_stress_mean_pct"] is not None and v["net_stress_mean_pct"]>0)
        log("main runs done",{k:out[k]["OOS"]["n"] for k in out})
        # paired A1-A0: daily stress $ P&L on shared eligible OOS days (non-excluded), same folds
        days=[d for d in range(oos_d0,nd) if d not in excl]
        def daily(tr):
            s=tr[tr.entry_ms>=IS1]; dd=((s.entry_ms-T0)//DAY).values; v=pd.Series(s.pnl_stress_usd.values).groupby(dd).sum()
            return np.array([v.get(d,0.0) for d in days])
        d0=daily(TR[0]); d1=daily(TR[1]); diff=d1-d0; pp,pci=boot(diff)
        fd={}
        for q,a,b_ in QS:
            mk=np.array([(ms(a)-T0)//DAY<=d<(ms(b_)-T0)//DAY for d in days]); fd[q]=float(diff[mk].mean())
        R["paired_A1_minus_A0"]=dict(unit="daily OOS stress $ P&L, shared eligible days",n_days=len(days),mean_diff_usd_per_day=float(diff.mean()),p=pp,ci95=pci,per_fold_mean=fd,folds_positive=sum(v>0 for v in fd.values()))
        # random entry baselines
        cand=np.where((G["t"]>=IS1)&C["inhours"]&~C["excl"]&~C["miss0"]&~C["near_fund"]&~C["gap"])[0]
        hrs=(G["t"][cand]%DAY)//H1; byh={hh:cand[hrs==hh] for hh in np.unique(hrs)}
        for slot,tr,thr in (("A0-1h",TR[0],th0),("A1-1h",TR[1],th1)):
            s=tr[tr.entry_ms>=IS1]; n=len(s)
            if n<2: out[slot]["random"]=None; continue
            sides=s.side.values; th=((s.entry_ms.values%DAY)//H1); cache={}; means=[]
            for sd in range(1000):
                rng=np.random.default_rng(sd); perm=rng.permutation(n); got=[]; occ=np.zeros(len(G["t"]),bool)
                for k in range(n):
                    side=int(sides[perm[k]]); pool=byh[th[k]]
                    for _ in range(200):
                        i=int(pool[rng.integers(len(pool))])
                        if occ[i]: continue
                        key=(i,side)
                        if key not in cache: cache[key]=sim(C,i,side,thr)[0]
                        r=cache[key]
                        if r is None: continue
                        je=int((r["exit_ms"]-T0)//M5)
                        if occ[i:je+1].any(): continue
                        occ[i:je+1]=True; got.append(r["net_stress_pct"]); break
                means.append(np.mean(got))
            means=np.array(means)*100; sm=out[slot]["OOS"]["net_stress_mean_pct"]
            out[slot]["random"]=dict(seeds=1000,mean_pct=float(means.mean()),p95_pct=float(np.percentile(means,95)),strategy_percentile=float((means<sm).mean()*100),beats_p95=bool(sm>np.percentile(means,95)))
        log("random baselines done")
        # +1 bar perturbation
        for slot,sig,thr,miss in (("A0-1h",sig0,th0,C["miss0"]),("A1-1h",sig1,th1,C["miss1"])):
            t2,_,_=run(C,sig,thr,miss,IS1,END,shift=1); m2=float(t2.net_stress_pct.mean()*100) if len(t2) else None; bm=out[slot]["OOS"].get("net_stress_mean_pct")
            out[slot]["perturb_plus1"]=dict(n=len(t2),net_stress_mean_pct=m2,material_improvement=bool(m2 is not None and bm is not None and m2>bm+0.05))
        # truncation
        R["truncation"]={}
        for cut in ("2025-01-01","2026-01-01"):
            c_=ms(cut); n_=(c_-T0)//M5
            Gc={k:v[:n_].copy() for k,v in G.items()}; Ac={k:v[:n_].copy() for k,v in A.items()}; Fc=features(Gc,Ac)
            ok=True
            for k_ in F:
                if not np.array_equal(F[k_][:n_],Fc[k_],equal_nan=True): ok=False
            ok&=np.array_equal(raw_signals(Fc,th0),sig0[:n_]) and np.array_equal(raw_signals(Fc,th1,zs),sig1[:n_])
            R["truncation"][cut]=bool(ok)
        # Holm m=13
        fam=json.load(open(FAM)); r4=json.load(open(R4RES))
        ps=[(f["id"],float(f["p_used"])) for f in fam]+[("T-053r3_1h",float(r4["holds"]["1h"]["OOS"].get("p_stress",1.0))),("T-053r3_4h",float(r4["holds"]["4h"]["OOS"].get("p_stress",1.0)))]
        if len(ps)!=11: raise Blocked("prior family != 11")
        for slot in ("A0-1h","A1-1h"): ps.append(("T-055 "+slot,float(out[slot]["OOS"].get("p_stress",1.0))))
        H=holm(ps); R["holm"]=dict(m=len(ps),inputs=ps,adj=H)
        for slot in out: out[slot]["holm_p"]=H["T-055 "+slot]
        # BTC informational (same rules; sized -> expect all size skips; plus unsized research view)
        Gb,Fb,Cb,exb,_,_,_,_=FULL["BTCUSDT"]; bt={}
        TB=T["BTCUSDT_research_unsized"]
        for slot,key,miss in (("A0-1h","A0",Cb["miss0"]),("A1-1h","A1",Cb["miss1"])):
            if TB[key] is None: bt[slot]=None; continue
            sg=raw_signals(Fb,TB[key]["slope_thr"],TB[key].get("z_star"))
            trS,skS,nsS=run(Cb,sg,TB[key]["slope_thr"],miss,IS1,END)
            trU,skU,nsU=run(Cb,sg,TB[key]["slope_thr"],miss,T0,END,sizer=lambda C_,i,eq,hw:(round(NMAX/C_["G"]["o"][i],12),NMAX))
            trU["slot"]="BTC-"+slot+"-unsized"; trU["symbol"]="BTCUSDT"; TR.append(trU)
            bt[slot]=dict(label="INFEASIBLE",sized_OOS=dict(n=len(trS),skips=skS,signals=nsS),unsized_IS=summ(trU,T0,IS1),unsized_OOS=summ(trU,IS1,END),folds_unsized=folds(trU[trU.entry_ms>=IS1]))
        R["BTC"]=bt
        # risk-control study (no m slot)
        rs={}
        isatr=np.nanmedian((F["atr_s"]/F["c_s"])[(G["t"]<IS1)&C["inhours"]])
        def ff(C_,i,eq,hw):
            e=C_["G"]["o"][i]; N=min(0.005*eq/(STOP+SIZEBUF),NMAX); q=math.floor(round(N/e/STEP,9))*STEP; N=q*e
            return (None,N) if N<NMIN else (round(q,3),N)
        def va(C_,i,eq,hw):
            e=C_["G"]["o"][i]; r=C_["F"]["atr_s"][i]/C_["F"]["c_s"][i]; N=min(NMIN*isatr/r*1.28,NMAX); q=math.floor(round(N/e/STEP,9))*STEP; N=q*e
            return (None,N) if N<NMIN else (round(q,3),N)
        def hv(C_,i,eq,hw):
            q,N=size(C_["G"]["o"][i])
            if q is None: return (None,N)
            if (hw-eq)/100>=0.03: q2=math.floor(round(q/2/STEP,9))*STEP; N2=q2*C_["G"]["o"][i]; return (None,N2) if N2<NMIN else (round(q2,3),N2)
            return q,N
        for slot,sig,thr,miss in (("A0-1h",sig0,th0,C["miss0"]),("A1-1h",sig1,th1,C["miss1"])):
            rs[slot]={}
            for nm,kw in (("baseline_initial_stop",{}),("fixed_fractional_0.5pct",dict(sizer=ff)),("vol_adjusted",dict(sizer=va)),("halve_after_-3pct_dd",dict(sizer=hv)),
                          ("hwm_giveback_50pct_after_0.5pct",dict(opt=dict(giveback=1))),("trailing_1pct_stop",dict(opt=dict(trail=1)))):
                t3,sk3,_=run(C,sig,thr,miss,IS1,END,**kw); d=summ(t3,IS1,END); rs[slot][nm]=dict(n=d["n"],net_stress_mean_pct=d.get("net_stress_mean_pct"),net_stress_usd=d.get("net_stress_usd"),maxdd_usd=d.get("maxdd_usd"),worst_usd=d.get("worst_trade_usd"),size_skips=sk3["size_skip"],p_stress=d.get("p_stress"))
        rs["note"]="vol_adjusted: N=$20*1.28*(IS median ATR%/current ATR%), floor $20 (else SKIP), cap $25.6. Trailing stop ratchets on 5m closes toward profit only. No m slot; not used for selection."
        R["risk_study"]=rs
        lev={}
        for slot in out:
            o_=out[slot]["OOS"]
            if not o_["n"]: continue
            worst=STOP+o_["max_gap_beyond_stop"]+GAPX; mn=TR[0 if slot=="A0-1h" else 1]; mn=mn[mn.entry_ms>=IS1]
            lev[slot]={}
            for L,liq in ((5,0.18),(10,0.084),(20,0.034)):
                marg=float(mn.notional.mean()/L)
                lev[slot][f"{L}x"]=dict(A_equal_notional=dict(margin_mean_usd=marg,margin_roi_mean_pct=float((mn.pnl_stress_usd/(mn.notional/L)).mean()*100),account_return_total_pct_of_100=float(mn.pnl_stress_usd.sum()),
                    liq_distance=liq,stop_plus_worst_gap=worst,headroom=liq-worst,status="FAIL" if worst>=liq else "OK"),
                    B_equal_margin=dict(label="OUTSIDE_RISK_LIMITS",notional_mean_usd=float(mn.notional.mean()*L),net_stress_usd_total=float(mn.pnl_stress_usd.sum()*L),worst_trade_usd=float(mn.pnl_stress_usd.min()*L),
                        breaches_gt_050=int((mn.pnl_stress_usd*L<-0.5).sum())))
        R["leverage"]=lev
        # labels (proposal)
        for slot in out:
            o_=out[slot]; O=o_["OOS"]; I=o_["IS"]; g={}
            g["1_oos_mean_gt0_and_holm"]=bool(O["n"] and O["net_stress_mean_pct"]>0 and o_["holm_p"]<0.05 and O.get("p_stress",1)<0.05)
            g["2_is_mean_gt0"]=bool(I["n"] and I["net_stress_mean_pct"]>0)
            g["3_incremental"]=bool(R["paired_A1_minus_A0"]["mean_diff_usd_per_day"]>0 and R["paired_A1_minus_A0"]["p"]<0.05) if slot=="A1-1h" else "n/a (baseline)"
            g["4_random_p95"]=bool(o_["random"] and o_["random"]["beats_p95"])
            g["5_perturb_trunc"]=bool(not o_["perturb_plus1"]["material_improvement"] and all(R["truncation"].values()))
            g["6_risk_skips_n"]=bool(O.get("breaches_gt_050",0)==0 and o_["size_skip_rate_OOS"]<=0.05 and o_["gap_skip_rate_OOS"]<=0.05 and O["n"]>=99)
            g["7_folds_ge5"]=o_["folds_positive"]>=5
            o_["gates"]=g
            if o_["gap_skip_rate_OOS"]>0.05: lab="DATA BLOCKED (gap-skips > 5%)"
            elif O["n"]<99: lab="INSUFFICIENT_SAMPLE"
            elif all(v is True for v in g.values() if v!="n/a (baseline)"): lab="PROVISIONAL (CANDIDATE gates met, capped by PIT_UNVERIFIED)"
            else: lab="NO EDGE"
            if o_["size_skip_rate_OOS"]>0.05 or O.get("breaches_gt_050",0): lab+=" + FAIL(size/loss gate)"
            o_["proposed_label"]=lab+"  [proposal; the Validator decides]"
        R["slots"]=out
        pd.concat(TR).to_csv(ROOT+"/trades.csv",index=False)
        R["label_note"]="Labels are proposals only. The Validator decides."
    except Blocked as e:
        R["label"]="DATA BLOCKED"; R["blocked_reason"]=str(e); log("DATA BLOCKED",e)
    json.dump(R,open(ROOT+"/results.json","w"),indent=1,default=lambda x: x.item() if hasattr(x,"item") else str(x))
    log("results.json written"); return R
if __name__=="__main__": main()
