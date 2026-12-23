"""حجم التداول كل 30 دقيقة اليوم (ألباكا SIP، متأخر 15 دقيقة)"""
import os, sys, json, urllib.request
from collections import OrderedDict
from datetime import datetime, timezone, timedelta
sym = sys.argv[1]
start = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
bars, tok = [], None
while True:
    url = f"https://data.alpaca.markets/v2/stocks/bars?symbols={sym}&timeframe=1Min&start={start}&limit=10000&feed=sip" + (f"&page_token={tok}" if tok else "")
    req = urllib.request.Request(url, headers={"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")})
    d = json.loads(urllib.request.urlopen(req, timeout=20).read())
    bars += d.get("bars", {}).get(sym, []); tok = d.get("next_page_token")
    if not tok: break
B = OrderedDict()
for b in bars:
    t = datetime.fromisoformat(b["t"].replace("Z", "+00:00")) + timedelta(hours=3)
    k = t.replace(minute=(t.minute // 30) * 30, second=0).strftime("%H:%M")
    x = B.setdefault(k, [0, 0, 1e9, 0, None])
    x[0] += b["v"]; x[1] += b["v"] * b.get("vw", b["c"]); x[2] = min(x[2], b["l"]); x[3] = max(x[3], b["h"]); x[4] = b["c"]
mx = max(v[1] for v in B.values())
print(f"VT {sym} آخر شمعة {bars[-1]['t']}")
for k, (v, dol, lo, hi, c) in B.items():
    print(f"VT {k}  ${dol/1e6:5.1f}M  {v/1e6:5.1f}M سهم  {lo:.3f}-{hi:.3f} آخر {c:.3f}  {'█' * int(dol / mx * 25)}")
