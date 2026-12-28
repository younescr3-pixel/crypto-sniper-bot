import os,requests
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
for feed in ["boats","overnight","sip"]:
    u=f"https://data.alpaca.markets/v2/stocks/bars?symbols=GEMI,HOUR,TSLA&timeframe=1Hour&start=2026-12-23T01:00:00Z&end=2026-12-23T09:00:00Z&feed={feed}"
    r=requests.get(u,headers=H); j=r.json() if r.ok else r.text[:200]
    print("FEED",feed,r.status_code,{k:len(v) for k,v in j.get("bars",{}).items()} if isinstance(j,dict) else j)
