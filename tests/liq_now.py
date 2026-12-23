import os, sys, json, urllib.request
from datetime import datetime, timezone, timedelta
syms = sys.argv[1:]
start = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
for feed in ("sip", "iex"):
    url = f"https://data.alpaca.markets/v2/stocks/bars?symbols={','.join(syms)}&timeframe=1Min&start={start}&limit=10000&feed={feed}"
    req = urllib.request.Request(url, headers={"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("bars", {})
    except Exception as e:
        print(feed, "err", e); continue
    for s in syms:
        b = d.get(s, [])
        vol = sum(x["v"] for x in b); dol = sum(x["v"] * x.get("vw", x["c"]) for x in b)
        last = b[-1]["t"] if b else "-"
        print(feed, s, f"bars={len(b)} vol={vol:,} dollars=${dol:,.0f} last={last}")
