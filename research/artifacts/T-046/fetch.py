import urllib.request,hashlib,csv,io,zipfile,os,concurrent.futures as cf
B="https://data.binance.vision/data/"
jobs=[]
for s in ["BTCUSDT","ETHUSDT"]:
  for y in range(2020,2027):
    for m in range(1,13):
      if (y,m)>(2026,9): continue
      ym=f"{y}-{m:02d}"
      jobs.append(B+f"futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{ym}.zip")
      jobs.append(B+f"spot/monthly/klines/{s}/1h/{s}-1h-{ym}.zip")
def get(u):
  fn="data/"+u.split("/")[-1]
  try:
    if not os.path.exists(fn):
      d=urllib.request.urlopen(u,timeout=60).read(); open(fn,"wb").write(d)
    d=open(fn,"rb").read(); h=hashlib.sha256(d).hexdigest()
    ck=urllib.request.urlopen(u+".CHECKSUM",timeout=60).read().decode().split()[0]
    z=zipfile.ZipFile(io.BytesIO(d)); t=z.read(z.namelist()[0]).decode().strip().splitlines()
    rows=len([l for l in t if l and l[0].isdigit()])
    return [fn[5:],u,h,ck==h,rows]
  except Exception as e: return [fn[5:],u,"MISSING:"+str(e)[:60],False,0]
with cf.ThreadPoolExecutor(8) as ex: res=list(ex.map(get,jobs))
w=csv.writer(open("data_manifest.csv","w",newline="")); w.writerow(["file","url","sha256","checksum_ok","rows"]); w.writerows(res)
print(sum(r[3] for r in res),len(res)); [print(r) for r in res if not r[3]]
