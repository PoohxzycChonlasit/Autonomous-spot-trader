# T-060 addendum: ETH 2022-09-11 and 2022-09-13 aggTrades vs raw trades (IS). Vision only, CHECKSUM verified.
import urllib.request,hashlib,io,zipfile,json,os,pandas as pd
B="https://data.binance.vision/data/futures/um/daily/"; OUT=os.path.dirname(os.path.abspath(__file__)); res=[]
def f(u):
    b=urllib.request.urlopen(u,timeout=120).read(); ck=urllib.request.urlopen(u+".CHECKSUM").read().decode().split()[0]; h=hashlib.sha256(b).hexdigest(); assert h==ck
    z=zipfile.ZipFile(io.BytesIO(b)); r=z.read(z.namelist()[0]); return pd.read_csv(io.BytesIO(r),header=0 if r[:1].isalpha() else None),h
for d in ("2022-09-11","2022-09-12","2022-09-13"):
    a,ha=f(f"{B}aggTrades/ETHUSDT/ETHUSDT-aggTrades-{d}.zip"); a.columns=["aid","p","q","ft","lt","t","m"]
    t,ht=f(f"{B}trades/ETHUSDT/ETHUSDT-trades-{d}.zip"); t.columns=["id","p","q","qq","t","m"]
    res.append(dict(day=d,agg_sha256=ha,trades_sha256=ht,agg_rows=len(a),agg_unique_ids=int(a.aid.nunique()),agg_exact_dup_rows=int(a.duplicated().sum()),
        agg_dup_ratio=float(a.duplicated().mean()),agg_qty=float(a.q.sum()),agg_qty_dedup=float(a.drop_duplicates().q.sum()),
        trades_rows=len(t),trades_unique_ids=int(t.id.nunique()),trades_exact_dup_rows=int(t.duplicated().sum()),trades_qty=float(t.q.sum())))
    print(res[-1],flush=True)
pd.DataFrame(res).to_csv(OUT+"/eth_2022-09-11_13_dup_check.csv",index=False)
