import os,requests,time
from datetime import datetime,timedelta,timezone
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
D="https://data.alpaca.markets/v2/stocks"
def get(u,p):
    out={};p=dict(p)
    while True:
        for _ in range(5):
            r=requests.get(u,headers=H,params=p)
            if r.status_code==429: time.sleep(3); continue
            break
        j=r.json()
        if not r.ok: print("LP ERR",r.status_code,str(j)[:150]); return out
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
now=datetime.now(timezone.utc); end=(now-timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-12-24","end":"2026-12-28T23:00:00Z","feed":"sip","limit":10000})
    for k,v in b.items(): dc[k]=sorted(v,key=lambda x:x["t"])[-1]
uni=[s for s,v in dc.items() if 0.3<=v["c"]<=10]
print("LP uni",len(uni),"end",end)
ah={}
for i in range(0,len(uni),200):   # آخر سعر أفتر (sip حتى 01:00Z)
    b=get(f"{D}/bars",{"symbols":",".join(uni[i:i+200]),"timeframe":"5Min","start":"2026-12-28T21:00:00Z","end":"2026-12-29T01:00:00Z","feed":"sip","limit":10000})
    for k,v in b.items(): ah[k]=v[-1]["c"]
rows=[]
for i in range(0,len(uni),100):
    b=get(f"{D}/bars",{"symbols":",".join(uni[i:i+100]),"timeframe":"5Min","start":"2026-12-29T01:00:00Z","end":end,"feed":"boats","limit":10000})
    for k,v in b.items():
        pc=dc[k]["c"]; dv=sum(x["v"]*x["c"] for x in v); vol=sum(x["v"] for x in v)
        hi=max(x["h"] for x in v); lo=min(x["l"] for x in v); last=v[-1]["c"]
        rows.append((k,pc,ah.get(k,pc),last,hi,lo,dv,vol,len(v),v[-1]["t"][11:16]))
print("LP traded",len(rows))
rows.sort(key=lambda r:-(r[3]/r[1]))
for r in rows[:25]: print("LP UP %s close=%.2f ah=%.2f now=%.2f (%+.0f%%) hi=%.2f lo=%.2f $=%.0fk vol=%d bars=%d last=%sZ"%(r[0],r[1],r[2],r[3],(r[3]/r[1]-1)*100,r[4],r[5],r[6]/1000,r[7],r[8],r[9]))
rows.sort(key=lambda r:-r[6])
for r in rows[:15]: print("LP DV %s close=%.2f now=%.2f (%+.0f%%) $=%.0fk"%(r[0],r[1],r[3],(r[3]/r[1]-1)*100,r[6]/1000))
