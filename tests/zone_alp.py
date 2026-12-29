import os,sys,requests
from datetime import datetime,timedelta,timezone
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
S=sys.argv[1] if len(sys.argv)>1 else "SEED"
now=datetime.now(timezone.utc)
d=requests.get("https://data.alpaca.markets/v2/stocks/bars",headers=H,params={"symbols":S,"timeframe":"1Day","start":(now-timedelta(days=10)).strftime("%Y-%m-%d"),"end":(now-timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ"),"feed":"sip"}).json()["bars"][S]
pc=[x for x in d if x["t"][:10]<now.strftime("%Y-%m-%d")][-1]["c"]
b=[]
for feed,end in (("sip",now-timedelta(minutes=16)),("iex",now)):
    j=requests.get("https://data.alpaca.markets/v2/stocks/bars",headers=H,params={"symbols":S,"timeframe":"1Min","start":now.strftime("%Y-%m-%dT09:00:00Z"),"end":end.strftime("%Y-%m-%dT%H:%M:%SZ"),"feed":feed,"limit":10000}).json()
    v=(j.get("bars") or {}).get(S,[])
    if feed=="sip": b=v; last_t=v[-1]["t"] if v else ""
    else: b+= [x for x in v if x["t"]>last_t]
lt=requests.get("https://data.alpaca.markets/v2/stocks/trades/latest",headers=H,params={"symbols":S,"feed":"iex"}).json()["trades"][S]
hi=max(x["h"] for x in b); hi_i=max(range(len(b)),key=lambda i:b[i]["h"])
base=min([pc]+[x["l"] for x in b[:hi_i]]); rng=hi-base
low_after=min([x["l"] for x in b[hi_i:]])
print("LP",S,"prevclose",pc,"hi",hi,"at",b[hi_i]["t"],"base",base,"low_after_hi",low_after,"last",lt["p"],lt["t"])
for f in (0.236,0.382,0.5,0.618,0.786): print("LP lvl %.1f%% %.4f"%(f*100,hi-f*rng))
vw=sum(x["vw"]*x["v"] for x in b if x["t"]>=now.strftime("%Y-%m-%dT14:30"))/max(1,sum(x["v"] for x in b if x["t"]>=now.strftime("%Y-%m-%dT14:30")))
print("LP vwap_reg %.4f"%vw, "vol",sum(x["v"] for x in b))
