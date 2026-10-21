# T-060 addendum: full-IS (2021-12-01..2024-06-30) scan of ETH/BTC aggTrades. Vision only, CHECKSUM verified.
# Per day: exact-duplicate rows, agg-id duplicates, single trade_id skip-size distribution (after dedup),
# per-5m-bar |aggTrades qty - kline volume| / kline volume (after dedup and raw). No P&L, no signals, no OOS.
import urllib.request,hashlib,io,zipfile,os,json,time,datetime as dt,concurrent.futures as cf,numpy as np,pandas as pd
B="https://data.binance.vision/data/futures/um/daily/"; OUT=os.path.dirname(os.path.abspath(__file__))
ART=os.path.abspath(OUT+"/.."); KD={"ETHUSDT":ART+"/T-053/run_r3/data/","BTCUSDT":ART+"/T-055/run_v3/data_btc/"}
LAST=dt.date(2024,6,30); M5=300000
import subprocess
def get(u):
    for k in range(8):
        r=subprocess.run(["curl","-sf","--max-time","90","--speed-limit","200000","--speed-time","15",u],capture_output=True)
        if r.returncode==0: return r.stdout
        time.sleep(2+2*k)
    raise RuntimeError("curl fail "+u)
def get_old(u):
    for k in range(5):
        try:
            r=urllib.request.urlopen(u,timeout=60); t0=time.time(); buf=[]
            while True:
                c=r.read(1<<20)
                if not c: break
                buf.append(c)
                if time.time()-t0>240: raise TimeoutError
            return b"".join(buf)
        except Exception as e: err=e; time.sleep(3+3*k)
    raise RuntimeError(f"{u} {err}")
def dl(sym,d):
    u=f"{B}aggTrades/{sym}/{sym}-aggTrades-{d}.zip"; b=get(u); ck=get(u+".CHECKSUM").decode().split()[0]; h=hashlib.sha256(b).hexdigest()
    return sym,d,b,h,ck
KL={}
def kline_vol(sym,d):
    ym=str(d)[:7]
    if (sym,ym) not in KL:
        z=zipfile.ZipFile(f"{KD[sym]}klines_5m__{sym}-5m-{ym}.zip"); raw=z.read(z.namelist()[0]); hdr=0 if raw[:1].isalpha() else None
        f=pd.read_csv(io.BytesIO(raw),header=hdr); f=f.iloc[:,[0,5]]; f.columns=["t","v"]; f["t"]=f.t.astype("int64"); f.loc[f.t>1e15,"t"]//=1000
        KL.clear(); KL[(sym,ym)]=f.set_index("t").v
    return KL[(sym,ym)]
EDGES=np.array([0,1,2,3,5,10,20,50,100,200,500,1000,10**4,10**6,10**12])
VED=np.array([0,1e-6,1e-4,1e-3,2e-3,5e-3,1e-2,2e-2,5e-2,0.1,0.5,1,1e9])
def proc(sym,d,b,h,ck):
    m=dict(symbol=sym,day=str(d),sha256=h,checksum_ok=h==ck)
    if h!=ck: return m,None,None
    z=zipfile.ZipFile(io.BytesIO(b)); raw=z.read(z.namelist()[0]); hdr=0 if raw[:1].isalpha() else None
    f=pd.read_csv(io.BytesIO(raw),header=hdr); del raw
    f.columns=["agg_trade_id","price","quantity","first_trade_id","last_trade_id","transact_time","is_buyer_maker"]
    a_=np.sort(f.agg_trade_id.values.astype("int64")); nad=int((np.diff(a_)==0).sum())
    # exact duplicates imply duplicate agg_trade_id, so the full-row check is only needed when agg-id dups exist
    m["rows"]=len(f); m["agg_id_dup_rows"]=nad; m["exact_dup_rows"]=int(f.duplicated().sum()) if nad else 0
    m["agg_id_dup_not_exact"]=m["agg_id_dup_rows"]-m["exact_dup_rows"]; m["dup_ratio"]=m["exact_dup_rows"]/max(1,len(f))
    raw_q=f; f=(f.drop_duplicates() if nad else f).sort_values("agg_trade_id")
    ft=f.first_trade_id.values.astype("int64"); lt=f.last_trade_id.values.astype("int64"); aid=f.agg_trade_id.values.astype("int64")
    gs=ft[1:]-lt[:-1]-1; pos=gs[gs!=0]
    m["agg_id_gaps_dedup"]=int((np.diff(aid)!=1).sum()); m["tid_gaps_dedup"]=int(len(pos)); m["tid_neg_dedup"]=int((pos<0).sum())
    m["max_skip"]=int(pos.max()) if len(pos) else 0; m["n_skip_gt100"]=int((pos>100).sum())
    hist=np.histogram(np.clip(pos[pos>0],0,10**12-1),EDGES)[0]
    tt=f.transact_time.values.astype("int64"); tt=np.where(tt>1e15,tt//1000,tt)
    d0=int(pd.Timestamp(str(d),tz="UTC").value//10**6); kv=kline_vol(sym,d); grid=d0+np.arange(288)*M5
    kvv=kv.reindex(grid).values.astype(float)
    def rel(q,t):
        bi=np.clip((t-d0)//M5,0,287); a=np.bincount(bi,weights=q,minlength=288)
        return np.abs(a-kvv)/np.where(kvv>0,kvv,np.nan)
    r_d=rel(f.quantity.values,tt)
    t2=raw_q.transact_time.values.astype("int64"); t2=np.where(t2>1e15,t2//1000,t2); r_r=rel(raw_q.quantity.values,t2)
    ok=~np.isnan(r_d)
    m.update(kline_missing_bars=int(np.isnan(kvv).sum()),vol_reldiff_max_dedup=float(np.nanmax(r_d)) if ok.any() else None,
             vol_reldiff_p99_dedup=float(np.nanpercentile(r_d,99)) if ok.any() else None,bars_gt_0p5pct_dedup=int((r_d>0.005).sum()),
             bars_gt_0p5pct_raw=int((r_r>0.005).sum()),vol_reldiff_max_raw=float(np.nanmax(r_r)) if ok.any() else None)
    vh=np.histogram(r_d[ok],VED)[0]
    return m,hist,vh
if __name__=="__main__":
    days=[dt.date(2021,12,1)+dt.timedelta(i) for i in range((LAST-dt.date(2021,12,1)).days+1)]
    JL=OUT+"/is_scan_progress.jsonl"; done={}
    if os.path.exists(JL):
        for line in open(JL): x=json.loads(line); done[(x["m"]["symbol"],x["m"]["day"])]=x
    jobs=[(s,d) for s in ("ETHUSDT","BTCUSDT") for d in days if (s,str(d)) not in done]; rows=[]; H=np.zeros(len(EDGES)-1,int); V=np.zeros(len(VED)-1,int); allskips={}
    def bounded(ex,jobs,ahead=3):
        from collections import deque
        q=deque()
        for j in jobs:
            q.append(ex.submit(dl,*j))
            if len(q)>ahead: yield q.popleft().result()
        while q: yield q.popleft().result()
    with cf.ThreadPoolExecutor(3) as ex:   # 3 download threads, bounded prefetch; processing strictly sequential in this one process
        for k,(sym,d,b,h,ck) in enumerate(bounded(ex,jobs)):
            assert d<=LAST
            m,hh,vh=proc(sym,d,b,h,ck); del b
            open(JL,"a").write(json.dumps(dict(m=m,h=None if hh is None else hh.tolist(),v=None if vh is None else vh.tolist()))+"\n")
            if k%100==0: print(k,m,flush=True)
    for line in open(JL):
        x=json.loads(line); rows.append(x["m"])
        if x["h"] is not None: H+=np.array(x["h"]); V+=np.array(x["v"])
    df=pd.DataFrame(rows).sort_values(["symbol","day"]); df.to_csv(OUT+"/is_dup_and_volume_scan.csv",index=False)
    json.dump(dict(period="IS 2021-12-01..2024-06-30, ETHUSDT+BTCUSDT, after exact-dup removal",
        skip_size_hist=dict(edges=EDGES.tolist(),counts=H.tolist()),
        bar_vol_reldiff_hist=dict(edges=VED.tolist(),counts=V.tolist()),
        totals=dict(days=len(df),checksum_fail=int((~df.checksum_ok).sum()),days_with_exact_dups=df[df.exact_dup_rows>0][["symbol","day","rows","exact_dup_rows","dup_ratio"]].to_dict("records"),
                    days_agg_id_dup_not_exact=int((df.agg_id_dup_not_exact>0).sum()),skips_gt100=int(df.n_skip_gt100.sum()),max_skip=int(df.max_skip.max()),
                    bars_gt_0p5pct_dedup=int(df.bars_gt_0p5pct_dedup.sum()),bars_gt_0p5pct_raw=int(df.bars_gt_0p5pct_raw.sum()))),
        open(OUT+"/is_threshold_distributions.json","w"),indent=1)
    print("done",flush=True)
