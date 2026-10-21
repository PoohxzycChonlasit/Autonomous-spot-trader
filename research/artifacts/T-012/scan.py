# RESEARCH_ONLY T-012 descriptive scan. No signals, no P&L.
import json,os,time,urllib.request,statistics as st
S=1672531200000; E=1790812800000  # 2023-01-01 .. 2026-10-01 UTC
IS_END=1735689600000  # 2025-01-01
def get(url,data=None):
    for i in range(4):
        try:
            r=urllib.request.Request(url,data=json.dumps(data).encode() if data else None,headers={'Content-Type':'application/json'})
            return json.load(urllib.request.urlopen(r,timeout=30))
        except Exception as e: err=e; time.sleep(2)
    raise err
def binance(sym,iv):
    reuse={('BTCUSDT','1h'):'/workspace/h1-spot/klines.json',('BTCUSDT','4h'):'/workspace/h2-mr4h/klines.json'}.get((sym,iv))
    if reuse:
        d=json.load(open(reuse)); return [r for r in d if S<=r[0]<E],'reused '+reuse
    out=[];t=S
    while t<E:
        b=get(f'https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={iv}&startTime={t}&endTime={E-1}&limit=1000')
        if not b: break
        out+=b; t=b[-1][0]+1
    return out,'fetched'
MS={'1h':3600e3,'4h':14400e3,'1d':86400e3}
def hl(coin,iv):
    out=[];t=S
    while t<E:
        b=get('https://api.hyperliquid.xyz/info',{'type':'candleSnapshot','req':{'coin':coin,'interval':iv,'startTime':int(t),'endTime':E}})
        if not b: break
        out+=[[c['t'],c['o'],c['h'],c['l'],c['c']] for c in b]
        nt=b[-1]['t']+1
        if nt<=t: break
        t=nt
        if len(b)<5000: break
    d={r[0]:r for r in out}; return [d[k] for k in sorted(d)],'fetched'
def funding(coin):
    out=[];t=S
    while t<E:
        b=get('https://api.hyperliquid.xyz/info',{'type':'fundingHistory','coin':coin,'startTime':t,'endTime':E})
        if not b: break
        out+=b; nt=b[-1]['time']+1
        if nt<=t or len(b)<500: break
        t=nt
    return out
K=[1,3,6,12]
def stats(rows,ivms,fund_h=None):
    o=[float(r[1]) for r in rows];h=[float(r[2]) for r in rows];l=[float(r[3]) for r in rows];c=[float(r[4]) for r in rows];ts=[r[0] for r in rows]
    tr=[h[0]-l[0]]+[max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,len(c))]
    atr=[None]*len(c)
    for i in range(13,len(c)):
        atr[i]=sum(tr[i-13:i+1])/14 if atr[i-1] is None else (atr[i-1]*13+tr[i])/14
    res={}
    for per,f in (('IS',lambda x:x<IS_END),('OOS',lambda x:x>=IS_END)):
        idx=[i for i in range(len(c)) if f(ts[i])]
        if len(idx)<30: res[per]=None; continue
        ab=[abs(c[i]/o[i]-1) for i in idx]
        d={'n':len(idx),'from':ts[idx[0]],'to':ts[idx[-1]],'med_abs_bar':st.median(ab),'mean_abs_bar':st.mean(ab),
           'med_range':st.median([(h[i]-l[i])/o[i] for i in idx]),
           'atr14_med':st.median([atr[i]/c[i] for i in idx if atr[i]])}
        for k in K:
            m=[abs(c[i+k]/c[i]-1) for i in idx if i+k<len(c) and f(ts[i+k])]
            d[f'k{k}']=m
        res[per]=d
    return res
COST={'binance_spot':{'rt':0.003,'min':5},'hl_perp':{'rt':0.0019,'min':10}}
TH=[0.0019,0.003,0.0038,0.006]
out={'label':'RESEARCH_ONLY','cells':[],'notes':[]}
fund={}
for coin in ['BTC','ETH']:
    try:
        f=funding(coin); fund[coin]={'n':len(f),'from':f[0]['time'] if f else None,'med_abs_hourly':st.median([abs(float(x['fundingRate'])) for x in f]) if f else None,'mean_abs_hourly':st.mean([abs(float(x['fundingRate'])) for x in f]) if f else None,'mean_signed_hourly':st.mean([float(x['fundingRate']) for x in f]) if f else None,'mean_signed_hourly_IS':st.mean([float(x['fundingRate']) for x in f if x['time']<IS_END] or [0]),'mean_signed_hourly_OOS':st.mean([float(x['fundingRate']) for x in f if x['time']>=IS_END] or [0])}
    except Exception as e: fund[coin]={'error':'UNKNOWN '+str(e)}
out['funding']=fund
for venue in ['binance_spot','hl_perp']:
  for a in ['BTC','ETH']:
    for iv in ['1h','4h','1d']:
        cell={'venue':venue,'asset':a,'tf':iv}
        try:
            rows,src=binance(a+'USDT',iv) if venue=='binance_spot' else hl(a,iv)
            cell['source']=src;cell['bars']=len(rows)
            r=stats(rows,MS[iv])
        except Exception as e:
            cell['error']='UNKNOWN '+str(e); out['cells'].append(cell); continue
        for per in ('IS','OOS'):
            d=r[per]
            if d is None: cell[per]='UNKNOWN (insufficient data)'; continue
            rt=COST[venue]['rt']; hours={'1h':1,'4h':4,'1d':24}[iv]
            fh=fund.get(a,{}).get('mean_abs_hourly') if venue=='hl_perp' else 0
            p={k:d[k] for k in ['n','from','to','med_abs_bar','mean_abs_bar','med_range','atr14_med']}
            p['frac_bar_gt']={str(t):sum(x>t for x in d['k1'])/max(1,len(d['k1'])) for t in TH}
            for k in K:
                m=d[f'k{k}']; fd=(fh or 0)*hours*k
                rtk=rt+fd; need=2*rtk; med=st.median(m)
                sg=(fund.get(a,{}).get('mean_signed_hourly_'+per) or 0)*hours*k if venue=='hl_perp' else 0
                p[f'k{k}']={'signed_funding_long_pays':sg,'signed_funding_short_pays':-sg,'hold_h':hours*k,'med_abs':med,'funding_drag_est':fd,'rt_cost':rtk,'gross_needed':need,'ratio_needed_to_med':need/med,
                  'rt_cost_pct_of_med':rtk/med,'frac_gt_rt':sum(x>rtk for x in m)/len(m),'frac_gt_needed':sum(x>need for x in m)/len(m),'n':len(m)}
            atrp=d['atr14_med']; notional=min(100,max(5,2/atrp))
            p['sizing']={'notional_at_2usd_risk_1xATR':notional,'cost_usd_rt_ex_funding':notional*rt,'cost_pct_of_2usd_risk':notional*rt/2,'min_order_pct_of_100':COST[venue]['min'],'min_order_ok':COST[venue]['min']<=20}
            cell[per]=p
        out['cells'].append(cell); print(venue,a,iv,cell.get('bars'),flush=True)
json.dump(out,open('scan.json','w'),indent=1,default=str)
