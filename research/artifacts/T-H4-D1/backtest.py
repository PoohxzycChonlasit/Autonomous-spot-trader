# H4-D1-TSMOM test #4 - RESEARCH_ONLY backtest. Params read from params.json (frozen, unchanged).
import json,hashlib,datetime as dt,numpy as np,csv,sys
P=json.load(open("params.json"));PF=P["parameters_frozen"]
SMA_N,ATR_N,SM=PF["sma_n"],PF["atr_n"],PF["stop_atr_mult"]
FEE,SLIP=P["costs"]["fee_per_side"],P["costs"]["slip_per_side"]
IS=P["date_ranges_fixed"]["IS"];OOS=P["date_ranges_fixed"]["OOS"]
EQ=100.0;RISK=2.0;HALT=15.0
rng=np.random.default_rng(20261014)
def D(ms):return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).strftime("%Y-%m-%d")
def load(a):
    k=json.load(open(f"klines_{a}.json"));d=[D(x[0]) for x in k]
    o,h,l,c=(np.array([float(x[j]) for x in k]) for j in (1,2,3,4))
    sma=np.full(len(c),np.nan)
    for i in range(SMA_N-1,len(c)):sma[i]=c[i-SMA_N+1:i+1].mean()
    tr=np.r_[h[0]-l[0],np.maximum.reduce([h[1:]-l[1:],abs(h[1:]-c[:-1]),abs(l[1:]-c[:-1])])]
    atr=np.full(len(c),np.nan);atr[ATR_N-1]=tr[:ATR_N].mean()
    for i in range(ATR_N,len(c)):atr[i]=(atr[i-1]*(ATR_N-1)+tr[i])/ATR_N
    return dict(d=np.array(d),o=o,h=h,l=l,c=c,sma=sma,atr=atr)
def notional(sf):return min(max(RISK/sf,5.0),100.0)
def stop_exit(X,j,stop):return (X["o"][j],"stop_gap") if X["o"][j]<=stop else (stop,"stop")
def net(ep,xp,typ,fee,slip,stopslip):
    s2=slip*(stopslip if typ.startswith("stop") else 1)
    return xp*(1-s2)*(1-fee)/(ep*(1+slip)*(1+fee))-1
# cleaner explicit loop (the one actually used)
def sim2(X,fee=FEE,slip=SLIP,adv=0.0,stopslip=1.0,end_date=OOS[1]):
    T=[];n=len(X["c"]);pos=None;pend=None
    for j in range(1,n):
        if pos and pend==j:  # trend exit at this open
            pos.update(xi=j,xp=X["o"][j],typ="trend",days=j-pos["ei"]);T.append(pos);pos=None;pend=None
        if pos and X["l"][j]<=pos["stop"]:
            xp,t=stop_exit(X,j,pos["stop"]);pos.update(xi=j,xp=xp,typ=t,days=j-pos["ei"]+1);T.append(pos);pos=None
        if pos and pend is None and X["c"][j]<X["sma"][j]:
            if j+1<n:pend=j+1
        if pos is None and j+1<n and X["c"][j]>X["sma"][j] and X["c"][j-1]<=X["sma"][j-1] and IS[0]<=X["d"][j+1]<=end_date:
            e=j+1;ep=X["o"][e]*(1+adv);stop=ep-SM*X["atr"][j];sf=(ep-stop)/ep
            pos=dict(si=j,ei=e,ep=ep,stop=stop,sf=sf,N=notional(sf));pend=None
            # entry bar e processed next iteration (stop/trend checks on bar e)
    if pos:pos.update(xi=n-1,xp=X["c"][n-1],typ="eod_open",days=n-1-pos["ei"]+1);T.append(pos)
    for t in T:
        t["net"]=net(t["ep"],t["xp"],t["typ"],fee,slip,stopslip);t["usd_base"]=t["N"]*t["net"];t["risk_usd"]=t["N"]*t["sf"]
        t["entry_date"]=X["d"][t["ei"]];t["exit_date"]=X["d"][t["xi"]]
    return T
def split(T,r):return [t for t in T if r[0]<=t["entry_date"]<=r[1]]
def dd_curve(pnl):eq=np.cumsum(pnl);pk=np.maximum.accumulate(np.r_[0,eq])[1:];return float((pk-eq).max()) if len(eq) else 0.0
def mtm_series(X,T,scale=None):
    """daily close MTM $ pnl (non-compounding) for list of trades; scale: per-trade list of (from_idx,k) reductions"""
    n=len(X["c"]);pnl=np.zeros(n)
    for t in T:
        u=t["N"]/(t["ep"]*(1+SLIP)*(1+FEE));cost=t["N"];real=0.0;segs=t.get("scale",[])
        for j in range(t["ei"],t["xi"]+1):
            for (si,k) in segs:
                if si==j:  # partial sell at open of j
                    sell=u*(1-k);real+=sell*X["o"][j]*(1-SLIP)*(1-FEE);cost_frac=(1-k);u*=k
            if j==t["xi"]:
                s2=SLIP;real+=u*t["xp"]*(1-s2)*(1-FEE);val=0
            else:val=u*X["c"][j]
            pnl[j]=real+val-cost
        pnl[t["xi"]+1:]+=0
        # convert cumulative to carry forward
        pnl[t["xi"]+1:]+=0
        t["_final"]=real-cost
        # store cumulative trade pnl per day in a separate array
        t["_cum"]=(t["ei"],pnl[t["ei"]:t["xi"]+1].copy());pnl[t["ei"]:t["xi"]+1]=0
    tot=np.zeros(n)
    for t in T:
        a,cum=t["_cum"];tot[a:a+len(cum)]+=cum;tot[a+len(cum):]+=t["_final"]
    return tot
def maxdd(eq):pk=np.maximum.accumulate(np.r_[0,eq])[1:];dd=pk-eq;return float(dd.max()),int(dd.argmax())
def boot(x,B=5000,blk=5):
    x=np.asarray(x);n=len(x)
    if n<2:return [None,None]
    blk=min(blk,n);nb=int(np.ceil(n/blk));m=[]
    for _ in range(B):
        st=rng.integers(0,n-blk+1,nb);s=np.concatenate([x[s:s+blk] for s in st])[:n];m.append(s.mean())
    return [float(np.percentile(m,2.5)),float(np.percentile(m,97.5))]
def stats(X,T,r):
    bars=int(((X["d"]>=r[0])&(X["d"]<=r[1])).sum())
    if not T:return dict(n=0,bars=bars)
    x=np.array([t["net"] for t in T]);usd=np.array([t["usd_base"] for t in T])
    eq=mtm_series(X,[dict(t) for t in T]);a=np.searchsorted(X["d"],r[0]);b=np.searchsorted(X["d"],r[1],side="right")
    seg=eq[a:b]-(eq[a-1] if a>0 else 0)
    return dict(n=len(T),mean_net_pct=100*x.mean(),median_net_pct=100*float(np.median(x)),win_pct=100*(x>0).mean(),
        total_net_pct_sum=100*x.sum(),total_usd=float(usd.sum()),time_in_market_pct=100*sum(t["days"] for t in T)/bars,
        maxdd_usd_mtm=maxdd(seg)[0],maxdd_usd_closed=dd_curve(usd),worst_trade_usd=float(usd.min()),
        mean_notional=float(np.mean([t["N"] for t in T])),mean_risk_usd=float(np.mean([t["risk_usd"] for t in T])),
        exit_types={k:sum(t["typ"]==k for t in T) for k in set(t["typ"] for t in T)},bars=bars)
def rand_baseline(X,T,R=1000):
    a=int(np.searchsorted(X["d"],OOS[0]));b=int(np.searchsorted(X["d"],OOS[1],side="right"))-1
    durs=np.array([max(1,t["days"]) for t in T]);n=len(durs);out=[];tims=[]
    avail=(b-a+1)-durs.sum()
    for _ in range(R):
        dd=rng.permutation(durs);gaps=np.diff(np.r_[0,np.sort(rng.integers(0,avail+1,n)),avail]) # n+1 gaps
        pos=a;rs=[];held=0
        for k in range(n):
            pos+=gaps[k];e=pos;x=e+dd[k];ep=X["o"][e];stop=ep-SM*X["atr"][e-1];sf=(ep-stop)/ep;typ="time";xp=None
            for j in range(e,min(x,len(X["o"]))):
                if X["l"][j]<=stop:xp,typ=stop_exit(X,j,stop);held+=j-e+1;break
            if xp is None:
                if x<len(X["o"]):xp=X["o"][x]
                else:xp=X["c"][-1]
                held+=dd[k]
            rs.append(net(ep,xp,typ,FEE,SLIP,1.0));pos=x
        out.append(np.mean(rs));tims.append(held/(b-a+1))
    out=np.array(out);return out,np.array(tims)
def combined(XS,TS):
    """Combined $100 account. Scaling method: when an entry occurs while the other asset is open and
    current open notional + new notional > $100, both scaled by k=100/(sum): the open position is partially
    sold at that same open (with fee+slip) down to k*its current notional; new entry sized k*N. No re-upsizing later."""
    ev=sorted([(t["entry_date"],a,t) for a in TS for t in TS[a]],key=lambda z:z[0])
    for dte,a,t in ev:
        t["scale"]=[];t["N_eff"]=t["N"]
    for dte,a,t in ev:
        other=[o for b in TS if b!=a for o in TS[b] if o["entry_date"]<dte<=o["exit_date"] and not (o["exit_date"]==dte and o["typ"]=="trend")]
        if other:
            o=other[0];Xo=XS[[b for b in TS if b!=a][0]];j=int(np.searchsorted(Xo["d"],dte))
            cur=o["N_eff"]
            if cur+t["N"]>100:
                k=100/(cur+t["N"]);o["scale"].append((j,k));o["N_eff"]=cur*k;t["N"]=t["N"]*k;t["N_eff"]=t["N"];t["scaled_k"]=k;o.setdefault("scaled_by",[]).append((dte,k))
    tot=None;per={}
    for a in TS:
        s=mtm_series(XS[a],TS[a]);per[a]=s;tot=s if tot is None else tot+s
    d=XS["BTC"]["d"];res={}
    for nm,r in [("FULL",(IS[0],OOS[1])),("IS",IS),("OOS",OOS)]:
        i0=int(np.searchsorted(d,r[0]));i1=int(np.searchsorted(d,r[1],side="right"))
        seg=tot[i0:i1]-(tot[i0-1] if i0>0 else 0);m,ix=maxdd(seg)
        pk=np.maximum.accumulate(np.r_[0,seg])[1:];h=np.where(pk-seg>=HALT)[0]
        res[nm]=dict(maxdd_usd=m,maxdd_date=str(d[i0+ix]),halt15_first_trip=(str(d[i0+h[0]]) if len(h) else None),end_pnl_usd=float(seg[-1]),
            per_asset_maxdd_usd={a:maxdd(per[a][i0:i1]-(per[a][i0-1] if i0>0 else 0))[0] for a in per})
    for a in TS:
        for t in TS[a]:t["usd_scaled"]=t["_final"]
    return res
def bh(X,r):
    a=int(np.searchsorted(X["d"],r[0]));b=int(np.searchsorted(X["d"],r[1],side="right"))-1
    return 100*net(X["o"][a],X["c"][b],"bh",FEE,SLIP,1)
if __name__=="__main__":
    XS={a:load(a) for a in ["BTC","ETH"]};R={"label":"RESEARCH_ONLY","candidate":P["candidate_id"],"test":P["test_number"],"assets":{}}
    TS={a:sim2(XS[a]) for a in XS};BL={}
    for a,X in XS.items():
        T=TS[a];ti=split(T,IS);to=split(T,OOS);s_is=stats(X,ti,IS);s_o=stats(X,to,OOS)
        ci=boot([t["net"]*100 for t in to]);rb,tims=rand_baseline(X,to);pct=float(100*(rb<s_o["mean_net_pct"]/100).mean())
        sens={}
        for nm,kw in [("entry_open_x1.001",dict(adv=0.001)),("fee_0.075pct",dict(fee=0.00075)),("stop_slip_2x",dict(stopslip=2.0)),("all_three",dict(adv=0.001,fee=0.00075,stopslip=2.0))]:
            t2=split(sim2(X,**kw),OOS);x=np.array([t["net"] for t in t2]);sens[nm]=dict(n=len(t2),mean_net_pct=float(100*x.mean()) if len(x) else None,worst_usd=float(min(t["usd_base"] for t in t2)) if t2 else None)
        b=bh(X,OOS);worst=min([t["usd_base"] for t in T]) if T else 0
        if s_o["n"]<30:v="UNKNOWN"
        elif ci[0]>0 and pct>=95 and s_o["mean_net_pct"]>=0.30 and worst>=-4:v="PASS"
        else:v="REJECT"
        R["assets"][a]=dict(IS=s_is,OOS=s_o,OOS_bootstrap_ci95_mean_pct=ci,random_baseline_pctile=pct,random_mean_of_means_pct=float(100*rb.mean()),
            random_p95_pct=float(100*np.percentile(rb,95)),random_mean_tim_pct=float(100*tims.mean()),bh_oos_pct=b,bh_scaled_by_tim_pct=b*s_o["time_in_market_pct"]/100,
            worst_trade_usd_all=worst,risk_veto_gt4=worst<-4,sensitivity_OOS=sens,verdict=v)
        BL[a]=dict(random_means_pct=(100*rb).tolist(),random_tim_pct=(100*tims).tolist(),bh_oos_pct=b,method="1000 portfolios; n=H4 OOS n; durations=permutation of H4 OOS durations (exact total TIM, stops can shorten); random non-overlapping entry dates in OOS; entry at open, stop=open-2*ATR14(prev bar), same costs; exit at open after duration")
    R["combined"]=combined(XS,TS)
    R["overall_verdict"]="PASS" if all(R["assets"][a]["verdict"]=="PASS" for a in XS) else ("UNKNOWN" if any(R["assets"][a]["verdict"]=="UNKNOWN" for a in XS) else "REJECT")
    R["worst_trade_usd_scaled"]={a:float(min(t["usd_scaled"] for t in TS[a])) for a in TS}
    R["scaling_events"]=[dict(asset=a,entry=t["entry_date"],k=t["scaled_k"]) for a in TS for t in TS[a] if "scaled_k" in t]
    for a in TS:
        with open(f"oos_trades_{a}.csv","w",newline="") as f:
            w=csv.writer(f);w.writerow(["signal_date","entry_date","exit_date","exit_type","entry_px","exit_px","stop","stop_frac","notional_base","risk_usd","net_pct","usd_base","notional_combined","usd_combined","days"])
            for t in split(TS[a],OOS):w.writerow([XS[a]["d"][t["si"]],t["entry_date"],t["exit_date"],t["typ"],round(t["ep"],2),round(t["xp"],2),round(t["stop"],2),round(t["sf"],5),round(notional(t["sf"]),2),round(t["risk_usd"],3),round(100*t["net"],3),round(t["usd_base"],3),round(t["N"],2),round(t["usd_scaled"],3),t["days"]])
    json.dump(R,open("results.json","w"),indent=1,default=float);json.dump(BL,open("baselines.json","w"))
    print(json.dumps({a:{k:R["assets"][a][k] for k in R["assets"][a] if k!="IS"} for a in R["assets"]},indent=1,default=float));print(json.dumps(R["combined"],indent=1),R["overall_verdict"],R["worst_trade_usd_scaled"],len(R["scaling_events"]))
