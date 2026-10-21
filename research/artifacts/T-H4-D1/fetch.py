import json,urllib.request,datetime as dt
def ms(s):return int(dt.datetime.strptime(s,"%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()*1000)
for a in["BTC","ETH"]:
    out=[];st=ms("2022-11-01");end=ms("2026-10-01")
    while st<end:
        u=f"https://data-api.binance.vision/api/v3/klines?symbol={a}USDT&interval=1d&startTime={st}&endTime={end-1}&limit=1000"
        d=json.load(urllib.request.urlopen(u));
        if not d:break
        out+=d;st=d[-1][0]+86400000
    json.dump(out,open(f"klines_{a}.json","w"))
    gaps=[i for i in range(1,len(out)) if out[i][0]-out[i-1][0]!=86400000]
    print(a,len(out),dt.datetime.utcfromtimestamp(out[0][0]/1000),dt.datetime.utcfromtimestamp(out[-1][0]/1000),"gaps",gaps)
