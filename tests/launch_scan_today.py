import os,requests,time
from datetime import datetime,timedelta,timezone
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
D="https://data.alpaca.markets/v2/stocks"
def get(u,p):
    out={};p=dict(p)
    while True:
        r=requests.get(u,headers=H,params=p)
        if r.status_code==429: time.sleep(3); continue
        j=r.json()
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
now=datetime.now(timezone.utc); end=(now-timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-12-29","end":end,"feed":"sip"})
    for k,v in b.items(): dc[k]=v[-1]
cand=[s for s,x in dc.items() if 0.9<=x["l"]<=4 and x["h"]>=x["l"]*1.10]
print("LP cand",len(cand))
for st,lab in ((0.08,"8%"),(0.05,"5%")):
  pass
hits8=[];hits5=[]
for i in range(0,len(cand),50):
    mb=get(f"{D}/bars",{"symbols":",".join(cand[i:i+50]),"timeframe":"1Min","start":"2026-12-29T09:00:00Z","end":end,"feed":"sip","limit":10000})
    for s,b in mb.items():
        for k in range(30,len(b)):
            x=b[k]; pr=b[k-10:k]; pcl=pr[-1]["c"]
            if not(1.05<=pcl<=3.5): continue
            body=max(x["c"]/x["o"]-1,x["c"]/pcl-1)
            if body<0.05 or x["c"]<=x["o"]: continue
            ahi=max(y["h"] for y in pr)
            if x["c"]<ahi*1.03: continue
            rngm=sum((y["h"]-y["l"])/y["c"] for y in pr)/len(pr)
            calm=rngm<=0.015 and ahi<=x["o"]*1.03
            p30=b[k-30:k]; side=p30[-1]["c"]>=p30[0]["c"]*0.97 and max(y["h"] for y in p30)/min(y["l"] for y in p30)-1<=0.08
            rec=(s,x["t"][11:16],round(pcl,2),round(x["c"],2),round(body*100,1),calm,side)
            (hits8 if body>=0.08 else hits5).append(rec)
for r in hits8: print("LP H8",r)
print("LP H8 calm+side:",[r for r in hits8 if r[5] and r[6]])
print("LP H5 count",len(hits5),"calm+side:",[r for r in hits5 if r[5] and r[6]][:15])
