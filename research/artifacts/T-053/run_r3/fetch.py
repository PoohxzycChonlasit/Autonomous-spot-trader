# T-053 r3 fetch: data.binance.vision only, nothing after 2026-09-30.
import urllib.request,hashlib,csv,os,datetime as dt,concurrent.futures as cf
B="https://data.binance.vision/data/futures/um/"; S="ETHUSDT"
jobs=[]
d=dt.date(2021,12,1)
while d<=dt.date(2026,9,30):
    jobs.append(B+f"daily/metrics/{S}/{S}-metrics-{d}.zip"); d+=dt.timedelta(1)
y,m=2021,12
while (y,m)<=(2026,9):
    ym=f"{y}-{m:02d}"
    jobs+= [B+f"monthly/klines/{S}/5m/{S}-5m-{ym}.zip", B+f"monthly/premiumIndexKlines/{S}/1h/{S}-1h-{ym}.zip",
            B+f"monthly/markPriceKlines/{S}/5m/{S}-5m-{ym}.zip", B+f"monthly/fundingRate/{S}/{S}-fundingRate-{ym}.zip"]
    m+=1
    if m==13: y,m=y+1,1
def get(u):
    sub=u.split("/um/")[1].split("/")[1]+"_"+u.split("/")[-2] if "Klines" in u or "klines" in u else u.split("/um/")[1].split("/")[1]
    fn=f"data/{sub}__"+u.split("/")[-1]
    for k in range(4):
        try:
            if not os.path.exists(fn):
                b=urllib.request.urlopen(u,timeout=60).read(); open(fn,"wb").write(b)
            b=open(fn,"rb").read(); h=hashlib.sha256(b).hexdigest()
            ck=urllib.request.urlopen(u+".CHECKSUM",timeout=60).read().decode().split()[0]
            return [fn,u,h,ck,ck==h]
        except urllib.error.HTTPError as e:
            if e.code==404: return [fn,u,"MISSING_404","",False]
        except Exception as e: err=str(e)[:60]
    return [fn,u,"ERROR:"+err,"",False]
with cf.ThreadPoolExecutor(12) as ex: res=list(ex.map(get,jobs))
w=csv.writer(open("data_manifest.csv","w",newline="")); w.writerow(["file","url","sha256","vision_checksum","checksum_ok"]); w.writerows(res)
print("ok",sum(r[4] for r in res),"of",len(res)); [print(r[1],r[2]) for r in res if not r[4]]
