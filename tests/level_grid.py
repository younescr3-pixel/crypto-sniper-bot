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
def sim(b,pc,hi5,E,S,want):
    hi=0;hit_i=0;minpre=pc;low_after=1e9;dv=0
    for i,x in enumerate(b):
        dv+=x["v"]*x["c"]
        if i>=15 and hi>0:
            rng=hi-minpre; zE=hi-E*rng; stop=hi-S*rng
            if rng>0 and hi>=minpre*1.15 and (hi>hi5 or hi>=minpre*1.4) and i-hit_i>=10 and low_after>stop and dv>=300000 and x["l"]<=zE:
                t=x["t"][11:16]
                ses="PRE" if datetime.fromisoformat(x["t"].replace("Z","+00:00")).astimezone(NY).strftime("%H:%M")<"09:30" else "REG"
                if ses!=want: return None
                e=min(zE,x["o"]); tg=(hi-0.236*rng,hi,hi+0.272*rng)
                if x["l"]<=stop: return ((stop/e-1)*100,"stop",(1-stop/e)*100)
                r,why=run_trade(b,i,e,stop,tg); return (r,why,(1-stop/e)*100)
        if x["h"]>hi:
            minpre=min([pc]+[y["l"] for y in b[:i]]) if i else pc
            hi=x["h"];hit_i=i;low_after=1e9
        else: low_after=min(low_after,x["l"])
    return None
G={}
CP=[("PRE",E,S) for E in (0.382,0.5,0.6,0.65,0.7) for S in (0.618,0.786,0.9,1.0) if S>E+0.1]
CR=[("REG",E,S) for E in (0.236,0.3,0.35,0.382,0.45,0.5) for S in (0.5,0.618,0.7,0.786) if S>E+0.1]
for d in sorted(cand):
    cs={k:v for k,v in cand[d].items() if "dem" in v}; L=list(cs)
    s0=datetime.fromisoformat(d+"T04:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    s1=datetime.fromisoformat(d+"T16:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    mb={}
    for i in range(0,len(L),60): mb.update(get(f"{D}/bars",{"symbols":",".join(L[i:i+60]),"timeframe":"1Min","start":s0,"end":s1,"feed":"sip","limit":10000,"adjustment":"split"}))
    for s_,inf in cs.items():
        b=mb.get(s_,[])
        if len(b)<60: continue
        for c in CP+CR:
            r=sim(b,inf["pc"],inf["hi5"],c[1],c[2],c[0])
            if r: G.setdefault(c,[]).append(r)
    print("LP day",d)
for c in CP+CR:
    g=G.get(c,[])
    if not g: continue
    w=sum(r[0]>0 for r in g)
    print("LP GRID %s E=%.3f S=%.3f n=%d win=%.0f%% stop=%.0f%% avg=%.2f%% total=%.0f%% avgstop=%.1f%%"%(c[0],c[1],c[2],len(g),w*100/len(g),sum(r[1]=="stop" for r in g)*100/len(g),st.mean(r[0] for r in g),sum(r[0] for r in g),st.mean(r[2] for r in g)))
