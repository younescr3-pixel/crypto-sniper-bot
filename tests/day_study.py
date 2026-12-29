import os,requests,time,statistics as st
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
        if not r.ok: print("LP ERR",r.status_code,str(j)[:120]); return out
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-12-10","end":"2026-12-28T22:00:00Z","feed":"sip","limit":10000,"adjustment":"raw"})
    for k,v in b.items(): dc[k]=sorted(v,key=lambda x:x["t"])
days=["2026-12-14","2026-12-15","2026-12-16","2026-12-17","2026-12-18","2026-12-21","2026-12-22","2026-12-23","2026-12-24","2026-12-28"]
def sim(bars,i,e,stop,tgt,endt):
    for x in bars[i+1:]:
        if x["t"][11:16]>=endt: return (x["o"]/e-1)*100,"time"
        if x["l"]<=stop: return (stop/e-1)*100,"stop"
        if x["h"]>=tgt: return (tgt/e-1)*100,"tgt"
    return (bars[-1]["c"]/e-1)*100,"eod"
A=[];B=[]
for d in days:
    cand=[]
    for s,v in dc.items():
        idx=[k for k,x in enumerate(v) if x["t"][:10]==d]
        if not idx or idx[0]==0: continue
        k=idx[0]; pc=v[k-1]["c"]; x=v[k]
        if 0.8<=pc<=6 and x["h"]>=pc*1.2 and x["v"]*x["vw"]>=500000: cand.append((s,pc))
    mb={}
    for i in range(0,len(cand),50):
        mb.update(get(f"{D}/bars",{"symbols":",".join(s for s,_ in cand[i:i+50]),"timeframe":"1Min","start":d+"T09:00:00Z","end":d+"T21:00:00Z","feed":"sip","limit":10000}))
    endreg="18:00" if d=="2026-12-24" else "21:00"
    for s,pc in cand:
        bars=mb.get(s,[])
        pm=[x for x in bars if x["t"][11:16]<"14:30"]; rg=[x for x in bars if "14:30"<=x["t"][11:16]<endreg]
        if len(rg)<30: continue
        # A: premarket high break
        if pm:
            pmh=max(x["h"] for x in pm); pdv=sum(x["v"]*x["c"] for x in pm)
            if pmh>=pc*1.2 and pdv>=200000 and 1<=rg[0]["o"]<=5:
                for i,x in enumerate(rg[:60]):
                    if x["c"]>pmh and x["c"]>x["o"]:
                        e=x["c"]; lo=min(y["l"] for y in rg[max(0,i-4):i+1]); stop=max(lo,e*0.93)
                        r,why=sim(rg,i,e,stop,e*1.10,"16:00" if d!="2026-12-24" else "17:30")
                        A.append((d,s,x["t"][11:16],e,r,why)); break
        # B: VWAP reclaim after 9:45
        pv=vv=0; above=False; below=0; dlo=None; hi=pc
        for i,x in enumerate(rg):
            pv+=x["vw"]*x["v"] if x.get("vw") else x["c"]*x["v"]; vv+=x["v"]; vw=pv/max(vv,1); hi=max(hi,x["h"])
            if i<15: above=above or x["c"]>vw; continue
            if x["c"]>vw:
                if below>=3 and above and hi>=pc*1.2 and 1<=x["c"]<=5 and x["c"]>x["o"]:
                    av=st.mean(y["v"] for y in rg[max(0,i-10):i])
                    if x["v"]>=av:
                        e=x["c"]; stop=max(dlo,e*0.93); r,why=sim(rg,i,e,stop,e*1.10,"20:55" if d!="2026-12-24" else "17:55")
                        B.append((d,s,x["t"][11:16],e,r,why)); break
                above=True; below=0; dlo=None
            else:
                if above: below+=1; dlo=x["l"] if dlo is None else min(dlo,x["l"])
    print("LP day",d,"cand",len(cand))
for name,R in [("PMH",A),("VWAP",B)]:
    for r in R: print("LP ROW",name,r[0],r[1],r[2],"e=%.2f"%r[3],"%+.1f%%"%r[4],r[5])
    if R: print("LP SUM",name,"n=",len(R),"win=",sum(r[4]>0 for r in R),"avg=%.2f%%"%st.mean(r[4] for r in R),"sum=%.0f%%"%sum(r[4] for r in R),
              "tgt=",sum(r[5]=="tgt" for r in R),"stop=",sum(r[5]=="stop" for r in R))
