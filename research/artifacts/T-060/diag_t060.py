# T-060 aggTrades gap diagnosis. IS only (<=2024-06-30). data.binance.vision only. Sequential (concurrency 1). No P&L/signals.
import urllib.request,hashlib,io,zipfile,csv,json,os,numpy as np,pandas as pd
B="https://data.binance.vision/data/futures/um/daily/"; OUT=os.path.dirname(os.path.abspath(__file__))
DAYS={"ETHUSDT":["2021-12-04","2022-01-05","2022-06-13","2022-09-12","2022-09-20","2023-03-10","2023-08-17","2024-01-10","2024-03-01","2024-06-12"],
      "BTCUSDT":["2021-12-04","2022-05-11","2022-11-08","2023-03-15","2023-08-17","2023-10-16","2024-01-10","2024-03-01","2024-04-20","2024-06-12"]}
def fetch(u):
    b=urllib.request.urlopen(u,timeout=120).read(); ck=urllib.request.urlopen(u+".CHECKSUM",timeout=60).read().decode().split()[0]
    h=hashlib.sha256(b).hexdigest(); assert h==ck,("checksum",u); z=zipfile.ZipFile(io.BytesIO(b)); raw=z.read(z.namelist()[0])
    return raw,h
def rd(raw,cols):
    hdr=0 if raw[:1].isalpha() else None; f=pd.read_csv(io.BytesIO(raw),header=hdr)
    if hdr is None: f.columns=cols
    return f
AC=["agg_trade_id","price","quantity","first_trade_id","last_trade_id","transact_time","is_buyer_maker"]; TC=["id","price","qty","quote_qty","time","is_buyer_maker"]
summ=[]; gaps_all=[]; man=[]
for sym,days in DAYS.items():
    for d in days:
        assert d<="2024-06-30"
        ra,ha=fetch(f"{B}aggTrades/{sym}/{sym}-aggTrades-{d}.zip"); a=rd(ra,AC).sort_values("agg_trade_id"); del ra
        rt,ht=fetch(f"{B}trades/{sym}/{sym}-trades-{d}.zip"); t=rd(rt,TC); del rt
        man+= [[sym,d,"aggTrades",ha],[sym,d,"trades",ht]]
        t["time"]=t.time.astype("int64"); t["time"]=np.where(t.time>1e15,t.time//1000,t.time)
        t=t.sort_values("id"); tid=t.id.values.astype("int64")
        ibm=lambda s: s.astype(str).str.lower().eq("true").values
        ft=a.first_trade_id.values.astype("int64"); lt=a.last_trade_id.values.astype("int64"); aid=a.agg_trade_id.values
        gsz=ft[1:]-lt[:-1]-1; gi=np.where(gsz!=0)[0]
        # (b) are the "missing" trade ids present in the raw trades file?
        tset_lo,tset_hi=tid.min(),tid.max()
        missing_ids=np.concatenate([np.arange(lt[k]+1,ft[k+1]) for k in gi[gsz[gi]>0][:20000]]) if len(gi) else np.array([],np.int64)
        inraw=np.isin(missing_ids,tid)
        # raw trades file's own id continuity
        rg=np.diff(tid); 
        # aggregation consistency: trades covered by aggTrades ranges
        covered=int((lt-ft+1).sum())
        pos=np.searchsorted(ft,tid,side="right")-1; inside=(pos>=0)&(tid<=lt[np.clip(pos,0,None)])
        raw_outside_agg=int((~inside).sum())
        # raw-trades gap sizes vs agg gap sizes: do agg gaps coincide exactly with raw id gaps?
        rgi=np.where(rg>1)[0]; raw_gap_pairs=set(zip(tid[rgi].tolist(),tid[rgi+1].tolist()))
        agg_gap_pairs=set(zip(lt[gi].tolist(),ft[gi+1].tolist()))
        agg_gaps_matching_raw_gap=len(agg_gap_pairs&raw_gap_pairs)
        raw_gaps_inside_agg_rows=len(raw_gap_pairs-agg_gap_pairs)
        rgs=rg[rgi]-1
        # (c) properties of raw trades whose ids fall in agg gaps
        T=t.set_index("id"); mi=missing_ids[inraw]
        props={}
        if len(mi):
            sub=T.loc[mi]
            props=dict(n=len(sub),qty_zero=int((sub.qty==0).sum()),median_qty=float(sub.qty.median()),
                       share_buyer_maker=float(ibm(sub.is_buyer_maker).mean()),
                       same_time_as_neighbor_agg=None)
            # does a gap trade share price/time with the adjacent agg rows? (would indicate it should have merged / was excluded)
            at=a.transact_time.values.astype("int64"); at=np.where(at>1e15,at//1000,at)
            pr=a.price.values
            k=gi[gsz[gi]>0][:20000]; k=k[np.isin(lt[k]+1,tid)]; tm=T.loc[lt[k]+1]
            props["first_gap_trade_time_minus_prev_agg_ms_median"]=float(np.median(tm.time.values-at[k]))
            props["first_gap_trade_price_eq_prev_agg_price"]=float((tm.price.values==pr[k]).mean())
            props["first_gap_trade_price_eq_next_agg_price"]=float((tm.price.values==pr[k+1]).mean())
            props["first_gap_trade_ibm_eq_prev_agg"]=float((ibm(tm.is_buyer_maker)==ibm(a.is_buyer_maker.iloc[k])).mean())
        at=a.transact_time.values.astype("int64"); at=np.where(at>1e15,at//1000,at)
        hrs=((at[gi+1]%86400000)//3600000) if len(gi) else np.array([])
        summ.append(dict(symbol=sym,day=d,agg_rows=len(a),agg_id_gaps=int((np.diff(aid)!=1).sum()),tid_gaps=int(len(gi)),
            tid_gaps_neg_overlap=int((gsz<0).sum()),missing_ids_total=int(gsz[gsz>0].sum()),
            raw_trades_rows=len(t),raw_id_min=int(tset_lo),raw_id_max=int(tset_hi),raw_id_gaps=int((rg!=1).sum()),raw_id_dups=int((rg==0).sum()),
            agg_first_tid=int(ft[0]),agg_last_tid=int(lt[-1]),agg_covered_trades=covered,raw_ids_outside_agg_ranges=raw_outside_agg,agg_gaps_matching_raw_gap=agg_gap_pairs.__len__() and agg_gaps_matching_raw_gap,raw_gaps_inside_agg_rows=raw_gaps_inside_agg_rows,raw_gap_size_median=float(np.median(rgs)) if len(rgs) else None,raw_gap_size_max=int(rgs.max()) if len(rgs) else None,
            missing_ids_checked=int(len(missing_ids)),missing_ids_found_in_raw=int(inraw.sum()),
            agg_qty=float(a.quantity.sum()),raw_qty=float(t.qty.sum()),**{f"gap_{k}":v for k,v in props.items()}))
        for k in gi[:5000]: gaps_all.append([sym,d,int(aid[k+1]),int(lt[k]),int(ft[k+1]),int(gsz[k]),int(at[k+1]),int(at[k+1]-at[k])])
        print(summ[-1],flush=True); del a,t,T
pd.DataFrame(summ).to_csv(OUT+"/sample_day_summary.csv",index=False)
g=pd.DataFrame(gaps_all,columns=["symbol","day","agg_id_after","prev_last_tid","next_first_tid","gap_size","time_ms","dt_prev_agg_ms"]); g.to_csv(OUT+"/sample_gaps.csv",index=False)
csv.writer(open(OUT+"/sample_manifest.csv","w",newline="")).writerows([["symbol","day","kind","sha256_checksum_verified"]]+man)
# IS-only aggregate from T-055 gap_counts.csv (read-only)
gc=pd.read_csv(OUT+"/../T-055/run_v3/gap_counts.csv"); gc=gc[(gc.period=="IS")&(gc.day<="2024-06-30")]
gc["m"]=gc.day.str[:7]; gc.groupby(["symbol","m"]).agg(days=("day","count"),tid_gaps=("trade_id_gaps_within_day","sum"),rows=("rows","sum"),agg_id_gaps=("agg_id_gaps","sum"),max_day=("trade_id_gaps_within_day","max")).to_csv(OUT+"/is_monthly_gap_counts.csv")
