import os,sys,requests
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
S=sys.argv[1]
j=requests.get("https://data.alpaca.markets/v2/stocks/bars",headers=H,params={"symbols":S,"timeframe":"15Min","start":"2026-12-29T09:00:00Z","end":"2026-12-29T14:50:00Z","feed":"sip"}).json()["bars"][S]
for x in j: print("LP",x["t"][11:16],"o=%.3f h=%.3f l=%.3f c=%.3f vol=%d trades=%d avgsize=%d $=%.0fk"%(x["o"],x["h"],x["l"],x["c"],x["v"],x["n"],x["v"]/max(1,x["n"]),x["v"]*x["vw"]/1000))
