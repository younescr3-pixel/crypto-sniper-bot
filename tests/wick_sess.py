import os,requests,time,statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo("America/New_York")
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
        if not r.ok: print("LP ERR",r.status_code,str(j)[:120]); return out
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-08-20","end":"2026-12-28T22:00:00Z","feed":"sip","limit":10000,"adjustment":"split"})
    for k,v in b.items(): dc[k]=sorted(v,key=lambda x:x["t"])
print("LP daily",len(dc))
START="2026-09-28"
cand={}  # day -> {sym: info}
for s,v in dc.items():
    for k in range(20,len(v)):
        d=v[k]["t"][:10]
        if d<START: continue
        pc=v[k-1]["c"]; x=v[k]; dv=x["v"]*x["vw"]
        if not(0.05<=pc<=5) or dv<300000: continue
        hi5=max(y["h"] for y in v[k-5:k]); lows=[y["l"] for y in v[k-20:k]]
        info={"pc":pc,"hi5":hi5}
        if x["h"]>=min(pc,x["l"])*1.15 and dv>=1000000: info["dem"]=1
        lv=[]
        for lvl in (min(lows[-5:]),lows[-1]):
            t=sum(lvl*0.98<=y<=lvl*1.02 for y in lows)
            if t>=2 and x["l"]<=lvl*1.07 and x["l"]>=lvl*0.97*0.9: lv.append((lvl,t))
        if False: info["sup"]=max(lv,key=lambda z:z[1])[0]; info["lows20min"]=min(lows); info["ylow"]=lows[-1]
        if "dem" in info or "sup" in info: cand.setdefault(d,{})[s]=info
print("LP days",len(cand),"stockdays",sum(len(x) for x in cand.values()))
def run_trade(bars,i,e,stop,tg):
    hit=0;sold=0;pnl=0;cur=stop
    for x in bars[i+1:]:
        if x["l"]<=cur: pnl+=(1-sold)*(cur/e-1); return pnl*100,("stop" if hit==0 else f"t{hit}")
        while hit<3 and x["h"]>=tg[hit]:
            pnl+=(tg[hit]/e-1)/3; sold+=1/3; hit+=1; cur=max(cur,e)
        if hit==3: return pnl*100,"t3"
    return (pnl+(1-sold)*(bars[-1]["c"]/e-1))*100,(f"t{hit}" if hit else "eod")
W=[]
for d in sorted(cand):
    cs={k:v for k,v in cand[d].items() if "dem" in v}; L=list(cs)
    s0=datetime.fromisoformat(d+"T04:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    s1=datetime.fromisoformat(d+"T16:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    mb={}
    for i in range(0,len(L),60): mb.update(get(f"{D}/bars",{"symbols":",".join(L[i:i+60]),"timeframe":"1Min","start":s0,"end":s1,"feed":"sip","limit":10000,"adjustment":"split"}))
    for s_,inf in cs.items():
        b=mb.get(s_,[]); pc=inf["pc"]
        if len(b)<60: continue
        hi=0;hit_i=0;minpre=pc;low=1e9;low_i=0
        for i,x in enumerate(b):
            if x["h"]>hi:
                minpre=min([pc]+[y["l"] for y in b[:i]]) if i else pc
                hi=x["h"];hit_i=i;low=1e9;continue
            if x["l"]<low: low=x["l"];low_i=i
            base=minpre; rng=hi-base
            if rng<=0 or hi<base*1.15 or not(hi>inf["hi5"] or hi>=base*1.4): continue
            if i-hit_i>=5 and x["c"]>=low*1.05 and low<1e9:
                r=(hi-low)/rng*100
                W.append((d,s_,r,pc<1,low_i-hit_i,(hi/base-1)*100,datetime.fromisoformat(b[low_i]["t"].replace("Z","+00:00")).astimezone(NY).strftime("%H:%M"))); break
    print("LP day",d,len(W))
import collections
def show(g,lab):
    if not g: return
    rs=sorted(x[2] for x in g); n=len(rs)
    print("LP WICK",lab,"n=",n,"median=%.0f%%"%rs[n//2],"p25=%.0f%%"%rs[n//4],"p75=%.0f%%"%rs[3*n//4])
    bk=collections.Counter(min(int(r//10)*10,100) for r in rs)
    print("LP BKT",lab," ".join(f"{k}-{k+10}%:{bk[k]*100/n:.0f}%" for k in range(0,110,10)))
    for lv in (23.6,38.2,50,61.8,78.6):
        print("LP NEAR",lab,lv,"within±5: %.0f%%"%(sum(abs(r-lv)<=5 for r in rs)*100/n))
show([x for x in W if x[6]<"09:30"],"PRE");show([x for x in W if x[6]>="09:30"],"REG")
show([x for x in W if x[6]<"09:30" and not x[3]],"PRE 1-5$");show([x for x in W if x[6]>="09:30" and not x[3]],"REG 1-5$")
for lab,g in (("PRE",[x for x in W if x[6]<"09:30"]),("REG",[x for x in W if x[6]>="09:30"])):
    n=len(g); print("LP BREAK",lab,"n=",n,"below61.8=%.0f%%"%(sum(x[2]>61.8 for x in g)*100/n),"below78.6=%.0f%%"%(sum(x[2]>78.6 for x in g)*100/n),"above38.2(bounced before)=%.0f%%"%(sum(x[2]<38.2 for x in g)*100/n))
