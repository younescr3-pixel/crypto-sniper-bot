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
        if not(0.05<=pc<1) or dv<300000: continue
        hi5=max(y["h"] for y in v[k-5:k]); lows=[y["l"] for y in v[k-20:k]]
        info={"pc":pc,"hi5":hi5}
        if x["h"]>=min(pc,x["l"])*1.15 and dv>=1000000: info["dem"]=1
        lv=[] if True else []
        cand_skip=1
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
R={"dem":[],"sup":[]}
for d in sorted(cand):
    cs=cand[d]; L=list(cs)
    s0=datetime.fromisoformat(d+"T04:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    s1=datetime.fromisoformat(d+"T16:00").replace(tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    mb={}
    for i in range(0,len(L),60): mb.update(get(f"{D}/bars",{"symbols":",".join(L[i:i+60]),"timeframe":"1Min","start":s0,"end":s1,"feed":"sip","limit":10000,"adjustment":"split"}))
    for s,inf in cs.items():
        b=mb.get(s,[])
        if len(b)<60: continue
        pc=inf["pc"]
        tm=lambda x:datetime.fromisoformat(x["t"].replace("Z","+00:00")).astimezone(NY)
        # 🔻
        if "dem" in inf:
            hi=0;hit_i=0;lomin_before=pc;low_after=1e9;dv=0
            for i,x in enumerate(b):
                dv+=x["v"]*x["c"]
                if i>=15 and hi>0:
                    base=min(pc,lomin_before); rng=hi-base
                    zh=hi-0.382*rng; stop=max(hi-0.618*rng*1.0, zh*0.93)*0.995 if False else max((hi-0.618*rng)*0.995, zh*0.93)
                    ok=hi>=base*1.15 and (hi>inf["hi5"] or hi>=base*1.4) and i-hit_i>=10 and low_after>hi-0.786*rng and dv>=300000
                    if ok and x["l"]<=zh:
                        e=min(zh,x["o"]); tg=(hi-0.236*rng,hi,hi+0.272*rng)
                        if x["l"]<=stop: R["dem"].append((d,s,tm(x).strftime("%H:%M"),e,(stop/e-1)*100,"stop"))
                        else:
                            r,why=run_trade(b,i,e,stop,tg); R["dem"].append((d,s,tm(x).strftime("%H:%M"),e,r,why))
                        break
                if x["h"]>hi:
                    if hi==0 or True: lomin_before=min([lomin_before]+[y["l"] for y in b[:i]]) if i else lomin_before
                    hi=x["h"];hit_i=i;low_after=1e9
                else: low_after=min(low_after,x["l"])
        # 🧱
        if "sup" in inf:
            lvl=inf["sup"];dv=0;tlow=1e9
            for i,x in enumerate(b):
                dv+=x["v"]*x["c"]; tlow=min(tlow,x["l"]); p=x["c"]
                if i<20: continue
                if tlow<lvl*0.97: break
                w=b[max(0,i-15):i+1]
                if lvl*1.015<=p<=lvl*1.07 and p<=inf["lows20min"]*1.12*10 and p<=max(y["c"] for y in w)*0.985 and dv>=200000:
                    o1=min(lvl*1.035,p*0.99); stop=max(lvl*0.97,o1*0.93)
                    t3=inf["hi5"] if inf["hi5"]>o1*1.12*1.03 else o1*1.2
                    tg=(o1*1.06,o1*1.12,t3)
                    for j in range(i+1,len(b)):
                        if b[j]["l"]<=o1:
                            if b[j]["l"]<=stop: R["sup"].append((d,s,tm(b[j]).strftime("%H:%M"),o1,(stop/o1-1)*100,"stop"))
                            else:
                                r,why=run_trade(b,j,o1,stop,tg); R["sup"].append((d,s,tm(b[j]).strftime("%H:%M"),o1,r,why))
                            break
                    else: R["sup"].append((d,s,tm(x).strftime("%H:%M"),o1,0.0,"nofill"))
                    break
    print("LP day",d,len(cs),len(R["dem"]),len(R["sup"]))
NM={"dem":"🔻","sup":"🧱"}
for k,rs in R.items():
    f=[r for r in rs if r[5]!="nofill"]
    if not f: continue
    pre=[r for r in f if r[2]<"09:30"]; reg=[r for r in f if r[2]>="09:30"]
    def S(g,lab):
        if not g: return
        w=sum(r[4]>0 for r in g); sl=sum(r[5]=="stop" for r in g)
        print("LP SUM",NM[k],lab,"n=",len(g),"win=",w,"stop=",sl,"winrate=%.0f%%"%(w/len(g)*100),"avg=%.2f%%"%st.mean(r[4] for r in g),"usd267=%.0f"%(sum(r[4] for r in g)*2.67))
    S(f,"all");S(pre,"pre");S(reg,"reg")
    for lo,hi_ in((0,0.3),(0.3,0.6),(0.6,1.01)): S([r for r in f if lo<=r[3]<hi_],f"px{lo}-{hi_}")
    months={}
    for r in f: months.setdefault(r[0][:7],[]).append(r)
    for m,g in sorted(months.items()): S(g,m)
