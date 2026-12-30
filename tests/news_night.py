import os,requests,time,statistics as st
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
NY=ZoneInfo("America/New_York"); UTC=ZoneInfo("UTC")
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
D="https://data.alpaca.markets/v2/stocks"
def get(u,p):
    out={};p=dict(p)
    while True:
        for _ in range(6):
            r=requests.get(u,headers=H,params=p)
            if r.status_code==429: time.sleep(3); continue
            break
        j=r.json()
        if not r.ok: print("LP ERR",r.status_code,str(j)[:100]); return out
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-09-20","end":"2026-12-29T22:00:00Z","feed":"sip","limit":10000,"adjustment":"raw"})
    for k,v in b.items(): dc[k]=sorted(v,key=lambda x:x["t"])
ev=[]
for s,v in dc.items():
    for k in range(1,len(v)-1):
        d=v[k]["t"][:10]
        if d<"2026-09-28": continue
        pc=v[k-1]["c"]; x=v[k]
        if 0.3<=pc<=10 and x["c"]>=pc*1.5 and x["v"]*x["vw"]>=5e6: ev.append((s,d,v[k+1]["t"][:10],pc,x))
print("LP events",len(ev))
def z(d,hm): return datetime.fromisoformat(f"{d}T{hm}").replace(tzinfo=NY).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
R=[]
for s,d,d2,pc,x in ev:
    reg=get(f"{D}/bars",{"symbols":s,"timeframe":"5Min","start":z(d,"15:55"),"end":z(d,"20:00"),"feed":"sip"}).get(s,[])
    if not reg: continue
    rc=reg[0]["c"] if reg[0]["t"]<z(d,"16:00") else x["c"]
    ah=[b for b in reg if b["t"]>=z(d,"16:00")]
    ahc=ah[-1]["c"] if ah else rc
    on=get(f"{D}/bars",{"symbols":s,"timeframe":"5Min","start":z(d,"20:00"),"end":z(d2,"04:00"),"feed":"boats"}).get(s,[])
    nx=get(f"{D}/bars",{"symbols":s,"timeframe":"5Min","start":z(d2,"04:00"),"end":z(d2,"16:00"),"feed":"sip"}).get(s,[])
    if not nx: continue
    pm=[b for b in nx if b["t"]<z(d2,"09:30")]; rg=[b for b in nx if b["t"]>=z(d2,"09:30")]
    r=dict(s=s,d=d,day=(x["c"]/pc-1)*100,closehi=x["c"]/x["h"],rc=rc,ahc=ahc,
           on_n=len(on),on_dv=sum(b["v"]*b["c"] for b in on),
           on_last=on[-1]["c"] if on else None,on_hi=max([b["h"] for b in on]) if on else None,
           pm_lo=min([b["l"] for b in pm]) if pm else None,pm_hi=max([b["h"] for b in pm]) if pm else None,
           op=rg[0]["o"] if rg else None,cl2=rg[-1]["c"] if rg else None)
    R.append(r)
print("LP usable",len(R))
pct=lambda a,b:(a/b-1)*100
def S(lab,vals):
    vals=[v for v in vals if v is not None]
    if vals: print("LP %s n=%d avg=%.1f%% median=%.1f%% up=%d%%"%(lab,len(vals),st.mean(vals),sorted(vals)[len(vals)//2],sum(v>0 for v in vals)*100/len(vals)))
for lab,g in (("ALL",R),("closed_strong(>=90% of high)",[r for r in R if r["closehi"]>=0.9]),("faded(<75% of high)",[r for r in R if r["closehi"]<0.75])):
    print("LP ===",lab,len(g))
    S("AH: close->AHclose",[pct(r["ahc"],r["rc"]) for r in g])
    S("Night: AHclose->night last",[pct(r["on_last"],r["ahc"]) if r["on_last"] else None for r in g])
    S("Night max up from AHclose",[pct(r["on_hi"],r["ahc"]) if r["on_hi"] else None for r in g])
    S("Buy AHclose -> sell next OPEN",[pct(r["op"],r["ahc"]) if r["op"] else None for r in g])
    S("Buy night last -> next OPEN",[pct(r["op"],r["on_last"]) if r["on_last"] and r["op"] else None for r in g])
    S("Buy night last -> PM low (drawdown)",[pct(r["pm_lo"],r["on_last"]) if r["on_last"] and r["pm_lo"] else None for r in g])
    S("Buy AHclose -> day2 close",[pct(r["cl2"],r["ahc"]) if r["cl2"] else None for r in g])
    print("LP night traded(>=$20k):",sum(1 for r in g if r["on_dv"]>=20000),"of",len(g))
