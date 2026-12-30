import os,requests
from datetime import datetime,timedelta,timezone
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
S="SEED"; now=datetime.now(timezone.utc)
j=requests.get("https://data.alpaca.markets/v2/stocks/bars",headers=H,params={"symbols":S,"timeframe":"15Min","start":"2026-12-29T17:00:00Z","end":(now-timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ"),"feed":"sip"}).json()["bars"][S]
for x in j: print("LP",x["t"][11:16],"o=%.3f h=%.3f l=%.3f c=%.3f v=%d"%(x["o"],x["h"],x["l"],x["c"],x["v"]))
lt=requests.get("https://data.alpaca.markets/v2/stocks/trades/latest",headers=H,params={"symbols":S,"feed":"iex"}).json()["trades"][S]
print("LP last",lt["p"],lt["t"])
