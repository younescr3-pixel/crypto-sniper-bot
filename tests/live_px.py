import os, sys, json, urllib.request
H = {"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")}
syms = sys.argv[1:]
u = f"https://data.alpaca.markets/v2/stocks/bars?symbols={','.join(syms)}&timeframe=1Min&start=2026-12-24T09:00:00Z&limit=10000&feed=sip"
B = {}; tok = None
while True:
    d = json.loads(urllib.request.urlopen(urllib.request.Request(u + (f"&page_token={tok}" if tok else ""), headers=H), timeout=30).read())
    for s, bs in d.get("bars", {}).items(): B.setdefault(s, []).extend(bs)
    tok = d.get("next_page_token")
    if not tok: break
for s in syms:
    bs = B.get(s, [])
    if not bs: print("LP", s, "no bars"); continue
    print("LP", s, "last", bs[-1]["c"], "at", bs[-1]["t"], "low", min(b["l"] for b in bs), "high", max(b["h"] for b in bs))
