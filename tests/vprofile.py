"""📊 أكثر الأسعار تداولاً اليوم (Volume Profile) من شموع ألباكا SIP دقيقة"""
import os, sys, json, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
sym = sys.argv[1]; step = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02
start = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
bars, tok = [], None
while True:
    url = f"https://data.alpaca.markets/v2/stocks/bars?symbols={sym}&timeframe=1Min&start={start}&limit=10000&feed=sip" + (f"&page_token={tok}" if tok else "")
    req = urllib.request.Request(url, headers={"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")})
    d = json.loads(urllib.request.urlopen(req, timeout=20).read())
    bars += d.get("bars", {}).get(sym, []); tok = d.get("next_page_token")
    if not tok: break
vp = defaultdict(float); tot = 0
for b in bars:
    lo, hi, v = b["l"], b["h"], b["v"]
    n = max(1, int(round((hi - lo) / step)) + 1)
    for k in range(n):
        p = round(round((lo + k * (hi - lo) / max(n - 1, 1)) / step) * step, 4)
        vp[p] += v / n
    tot += v
print(f"{sym} شموع {len(bars)} | آخر {bars[-1]['t']} | آخر سعر {bars[-1]['c']} | الحجم {tot:,.0f}")
top = sorted(vp.items(), key=lambda x: -x[1])[:12]
for p, v in sorted(top, key=lambda x: -x[0]):
    print(f"{p:.2f}  {v / tot * 100:5.1f}%  {'█' * int(v / top[0][1] * 30)}")
