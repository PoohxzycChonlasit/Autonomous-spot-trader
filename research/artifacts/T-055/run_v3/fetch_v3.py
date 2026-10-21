# T-055 v3 fetch + aggTrades->5m aggregation. data.binance.vision only; nothing dated after 2026-09-30.
# Integrity-only pass: writes per-day 5m aggregates + integrity stats; computes NO features/signals.
import urllib.request,hashlib,csv,os,io,zipfile,datetime as dt,concurrent.futures as cf,json,sys,time
import numpy as np, pandas as pd
ROOT=os.path.dirname(os.path.abspath(__file__)); B="https://data.binance.vision/data/futures/um/"
LAST=dt.date(2026,9,30); M5=300_000; DAY=86_400_000
def get(u,tries=5):
    for k in range(tries):
        try:
            r=urllib.request.urlopen(u,timeout=60); t0=time.time(); buf=[]
            while True:
                ch=r.read(1<<20)
                if not ch: break
                buf.append(ch)
                if time.time()-t0>240: raise TimeoutError("stalled download >240s")
            return b"".join(buf)
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            err=e
        except Exception as e: err=e
        time.sleep(2+3*k)
    raise RuntimeError(f"fetch fail {u}: {err}")
def checksum(u): b=get(u+".CHECKSUM"); return None if b is None else b.decode().split()[0]
def agg_day(sym,d):
    out=f"{ROOT}/agg/{sym}_{d}.npz"; meta=out[:-4]+".json"
    if os.path.exists(meta): return json.load(open(meta))
    assert d<=LAST
    u=B+f"daily/aggTrades/{sym}/{sym}-aggTrades-{d}.zip"
    b=get(u); 
    if b is None: m=dict(sym=sym,day=str(d),url=u,status="MISSING_404"); json.dump(m,open(meta,"w")); return m
    h=hashlib.sha256(b).hexdigest(); ck=checksum(u)
    m=dict(sym=sym,day=str(d),url=u,sha256=h,vision_checksum=ck,checksum_ok=(ck==h),bytes=len(b))
    if ck!=h: m["status"]="CHECKSUM_FAIL"; json.dump(m,open(meta,"w")); return m
    z=zipfile.ZipFile(io.BytesIO(b)); raw=z.read(z.namelist()[0]); del b
    first=raw[:200].split(b"\n")[0]; hdr=0 if first[:1].isalpha() else None
    f=pd.read_csv(io.BytesIO(raw),header=hdr,dtype={0:"int64"} if hdr is None else None); del raw
    if hdr is None: f.columns=["agg_trade_id","price","quantity","first_trade_id","last_trade_id","transact_time","is_buyer_maker"]
    tt=f.transact_time.values.astype("int64"); dg=np.unique(np.char.str_len(tt.astype(str)))
    m["ts_digits"]=dg.tolist()
    if len(dg)!=1 or dg[0] not in (13,16): m["status"]="UNIT_FAIL"; json.dump(m,open(meta,"w")); return m
    if dg[0]==16: tt=tt//1000
    ibm=f.is_buyer_maker.values
    if ibm.dtype!=bool: ibm=pd.Series(ibm).astype(str).str.lower().map({"true":True,"false":False}).values
    if pd.isna(ibm).any(): m["status"]="IBM_PARSE_FAIL"; json.dump(m,open(meta,"w")); return m
    ibm=ibm.astype(bool)
    aid=f.agg_trade_id.values.astype("int64"); ft=f.first_trade_id.values.astype("int64"); lt=f.last_trade_id.values.astype("int64")
    q=f.quantity.values.astype(float); del f
    o=np.argsort(aid,kind="stable"); aid,ft,lt,q,ibm,tt=aid[o],ft[o],lt[o],q[o],ibm[o],tt[o]
    d0=int(pd.Timestamp(str(d),tz="UTC").value//1_000_000)
    m["rows"]=int(len(aid)); m["out_of_day_rows"]=int(((tt<d0)|(tt>=d0+DAY)).sum())
    m["ts_nonmonotone"]=int((np.diff(tt)<0).sum())
    m["agg_id_dups"]=int((np.diff(aid)==0).sum()); m["agg_id_gaps"]=int((np.diff(aid)>1).sum())
    tg=np.zeros(len(aid),bool); tg[1:]=ft[1:]!=lt[:-1]+1
    m["trade_id_gaps"]=int(tg.sum())
    keep=(tt>=d0)&(tt<d0+DAY); bi=(tt-d0)//M5; bi=np.clip(bi,0,287)
    buy=np.bincount(bi[keep],weights=q[keep]*(~ibm[keep]),minlength=288)
    sell=np.bincount(bi[keep],weights=q[keep]*(ibm[keep]),minlength=288)
    cnt=np.bincount(bi[keep],minlength=288); gaps=np.bincount(bi[keep],weights=tg[keep],minlength=288).astype(int)
    fa=np.full(288,-1,np.int64); la=fa.copy(); ftid=fa.copy(); ltid=fa.copy()
    idx=np.where(keep)[0]
    if len(idx):
        bk=bi[idx]; chg=np.r_[True,bk[1:]!=bk[:-1]]; st=idx[chg]; en=np.r_[idx[np.where(chg)[0][1:]-1],idx[-1]]
        b_=bi[st]; fa[b_]=aid[st]; la[b_]=aid[en]; ftid[b_]=ft[st]; ltid[b_]=lt[en]
    np.savez_compressed(out,buy=buy,sell=sell,cnt=cnt,gaps=gaps,first_agg=fa,last_agg=la,first_tid=ftid,last_tid=ltid,
        first_row_ftid=np.array([ft[0] if len(ft) else -1]),last_row_ltid=np.array([lt[-1] if len(lt) else -1]))
    m["empty_bars"]=int((cnt==0).sum()); m["status"]="OK"; m["raw_zip_deleted"]="never written to disk (streamed in memory)"
    json.dump(m,open(meta,"w")); return m
def monthly(sym):
    rows=[]; y,mo=2021,12
    while (y,mo)<=(2026,9):
        ym=f"{y}-{mo:02d}"
        for kind,path in (("klines_5m",f"monthly/klines/{sym}/5m/{sym}-5m-{ym}.zip"),("markPriceKlines_5m",f"monthly/markPriceKlines/{sym}/5m/{sym}-5m-{ym}.zip"),("fundingRate",f"monthly/fundingRate/{sym}/{sym}-fundingRate-{ym}.zip")):
            fn=f"{ROOT}/data_btc/{kind}__{path.split('/')[-1]}"
            if not os.path.exists(fn):
                b=get(B+path); 
                if b is None: rows.append([fn,B+path,"MISSING_404","",False]); continue
                open(fn,"wb").write(b)
            h=hashlib.sha256(open(fn,"rb").read()).hexdigest(); ck=checksum(B+path); rows.append([fn,B+path,h,ck,ck==h])
        mo+=1
        if mo==13: y,mo=y+1,1
    return rows
if __name__=="__main__":
    syms=sys.argv[1:] or ["ETHUSDT","BTCUSDT"]
    if "BTCUSDT" in syms:
        r=monthly("BTCUSDT"); csv.writer(open(ROOT+"/btc_monthly_manifest.csv","w",newline="")).writerows([["file","url","sha256","vision_checksum","checksum_ok"]]+r)
        print("btc monthly ok",sum(x[4] for x in r),"/",len(r),flush=True)
    days=[dt.date(2021,12,1)+dt.timedelta(i) for i in range((LAST-dt.date(2021,12,1)).days+1)]
    for sym in syms:
        t0=time.time(); res=[]
        with cf.ThreadPoolExecutor(6) as ex:
            for k,m in enumerate(ex.map(lambda d: agg_day(sym,d),days)):
                res.append(m)
                if k%100==0: print(sym,k,m.get("status"),round(time.time()-t0),"s",flush=True)
        print(sym,"done",{s:sum(1 for x in res if x.get("status")==s) for s in set(x.get("status") for x in res)},flush=True)
