import os,requests,time,statistics as st
H={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
D="https://data.alpaca.markets/v2/stocks"
def get(u,p):
    out={};p=dict(p)
    while True:
        for _ in range(4):
            r=requests.get(u,headers=H,params=p)
            if r.status_code==429: time.sleep(3); continue
            break
        j=r.json()
        if not r.ok: print("LP ERR",r.status_code,str(j)[:150])
        for k,v in (j.get("bars") or {}).items(): out.setdefault(k,[]).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"]=j["next_page_token"]
a=requests.get("https://paper-api.alpaca.markets/v2/assets",headers=H,params={"status":"active","asset_class":"us_equity"}).json()
syms=[x["symbol"] for x in a if x.get("tradable") and x["exchange"] in("NASDAQ","NYSE","AMEX","ARCA","BATS") and x["symbol"].isalpha()]
print("LP assets",len(syms))
# daily closes for price filter
dc={}
for i in range(0,len(syms),200):
    b=get(f"{D}/bars",{"symbols":",".join(syms[i:i+200]),"timeframe":"1Day","start":"2026-12-10","end":"2026-12-29","feed":"sip","limit":10000,"adjustment":"raw"})
    for k,v in b.items(): dc[k]={x["t"][:10]:x for x in v}
uni=[s for s,v in dc.items() if any(0.8<=x["c"]<=6 for x in v.values())]
print("LP universe",len(uni))
nights=[("2026-12-14","2026-12-15"),("2026-12-15","2026-12-16"),("2026-12-16","2026-12-17"),("2026-12-17","2026-12-18"),("2026-12-21","2026-12-22"),("2026-12-22","2026-12-23"),("2026-12-23","2026-12-24"),("2026-12-28","2026-12-29")]
# Sunday nights: 12-13->14 and 12-27->28
nights+=[("2026-12-12","2026-12-14"),("2026-12-26","2026-12-28")]
res=[]
for d0,d1 in nights:
    prevday=max([k for k in dc.get("AAPL",{}) if k<=d0] or [d0]) if True else d0
    s=f"{d1}T01:00:00Z" if d1!=d0 else None
    s=(f"{d0}T01:00:00Z" if d0 in("2026-12-12","2026-12-26") else f"{d1}T01:00:00Z").replace(d0 if d0 in("2026-12-12","2026-12-26") else "x","x")
    st_=f"{d1}T00:55:00Z" if d0 not in("2026-12-12","2026-12-26") else f"{d1}T00:55:00Z"
    if d0 in("2026-12-12","2026-12-26"): st_=f"{'2026-12-14' if d0=='2026-12-12' else '2026-12-28'}T00:55:00Z"; st_={"2026-12-12":"2026-12-14T00:55:00Z","2026-12-26":"2026-12-28T00:55:00Z"}[d0]
    # overnight session for trading day d1 runs 8pm ET (01:00Z) on d1's previous calendar evening -> actually 01:00Z of d1
    en=st_[:10]+"T09:00:00Z"
    uni_n=[u for u in uni if any(0.8<=x["c"]<=6 for k,x in dc[u].items() if k<st_[:10])]
    nb={}
    for i in range(0,len(uni_n),100):
        nb.update(get(f"{D}/bars",{"symbols":",".join(uni_n[i:i+100]),"timeframe":"1Min","start":st_,"end":en,"feed":"boats","limit":10000}))
    hits=[]
    for sy,bars in nb.items():
        pc=[x for k,x in dc[sy].items() if k<st_[:10]]
        if not pc: continue
        ref=sorted(pc,key=lambda x:x["t"])[-1]["c"]
        if len(bars)<5: continue
        prev=ref
        for i,b in enumerate(bars):
            if b["c"]>=prev*1.08 and b["c"]>=ref*1.08 and 1.0<=prev<=5 and b["c"]>b["o"]:
                hits.append((sy,i,ref,bars)); break
            prev=b["c"]
    for sy,i,ref,bars in hits:
        e=bars[i]["c"]; after=bars[i+1:]
        dv=sum(x["c"]*x["v"] for x in bars)
        mx=max([x["h"] for x in after] or [e]); last=(after or [bars[i]])[-1]["c"]
        # target/stop sim
        tsim=None
        for x in after:
            if x["l"]<=e*0.93: tsim=-7;break
            if x["h"]>=e*1.10: tsim=10;break
        if tsim is None: tsim=(last/e-1)*100
        res.append(dict(n=st_[:10],s=sy,t=bars[i]["t"][11:16],ref=ref,e=e,mx=(mx/e-1)*100,last=(last/e-1)*100,ts=tsim,dv=dv,nb=len(bars)))
    print("LP night",st_[:10],"universe",len(uni_n),"with bars",len(nb),"hits",len(hits))
# premarket follow-up
for r in res:
    b=get(f"{D}/bars",{"symbols":r["s"],"timeframe":"1Min","start":r["n"]+"T09:00:00Z","end":r["n"]+"T14:30:00Z","feed":"sip","limit":10000}).get(r["s"],[])
    r["pm_lo"]=(min(x["l"] for x in b)/r["e"]-1)*100 if b else None
    r["pm_end"]=(b[-1]["c"]/r["e"]-1)*100 if b else None
for r in res:
    print("LP ROW %s %s %s ref=%.2f e=%.2f max=%+.0f%% exit4am=%+.0f%% tgt/stop=%+.0f%% $vol=%.0fk bars=%d pmLow=%s pmOpen=%s"%(r["n"],r["s"],r["t"],r["ref"],r["e"],r["mx"],r["last"],r["ts"],r["dv"]/1000,r["nb"],
      "%+.0f%%"%r["pm_lo"] if r["pm_lo"] is not None else "-", "%+.0f%%"%r["pm_end"] if r["pm_end"] is not None else "-"))
for lab,f in [("all",lambda r:True),("dv>=20k",lambda r:r["dv"]>=20000)]:
    g=[r for r in res if f(r)]
    if not g: continue
    print("LP SUM",lab,"n=",len(g),"exit4am win=",sum(r["last"]>0 for r in g),"avg=%.1f%%"%st.mean(r["last"] for r in g),
          "| tgt10/stop7 win=",sum(r["ts"]>0 for r in g),"avg=%.1f%%"%st.mean(r["ts"] for r in g),
          "| hold->9:30 avg=%.1f%%"%st.mean([r["pm_end"] for r in g if r["pm_end"] is not None] or [0]))
