"""أسهم 1.05–3.5 طلعت بشمعة دقيقة قوية بعد الإغلاق (ألباكا SIP، متأخر 15 دقيقة)"""
import os, json, urllib.request, urllib.parse
from datetime import datetime, timezone
H = {"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")}
get = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30).read())
syms = set()
m = get("https://data.alpaca.markets/v1beta1/screener/stocks/movers?top=50")
for g in m.get("gainers", []) + m.get("losers", []):
    syms.add(g["symbol"])
a = get("https://data.alpaca.markets/v1beta1/screener/stocks/most-actives?by=trades&top=100")
for g in a.get("most_actives", []):
    syms.add(g["symbol"])
import yfinance as yf
try:
    from yfinance import EquityQuery as Q
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.9, 4.0]), Q("gt", ["dayvolume", 100000])])
    for x in yf.screen(q, size=250, sortField="dayvolume", sortAsc=False).get("quotes", []):
        syms.add(x["symbol"])
except Exception as e:
    print("screen fail", e)
syms = sorted(s for s in syms if s.isalpha())
print("AJ checking", len(syms))
start = "2026-12-23T20:45:00Z"
hits = []
for k in range(0, len(syms), 100):
    u = f"https://data.alpaca.markets/v2/stocks/bars?symbols={','.join(syms[k:k+100])}&timeframe=1Min&start={start}&limit=10000&feed=sip"
    tok = None; B = {}
    while True:
        d = get(u + (f"&page_token={tok}" if tok else ""))
        for s, bs in d.get("bars", {}).items(): B.setdefault(s, []).extend(bs)
        tok = d.get("next_page_token")
        if not tok: break
    for s, bs in B.items():
        for i in range(10, len(bs)):
            b = bs[i]; pr = bs[i-10:i]
            if not (1.05 <= b["c"] <= 3.5) or b["t"] < "2026-12-23T21:00": continue
            ah = max(x["h"] for x in pr)
            if b["c"] >= ah * 1.03 and b["c"] > b["o"]:
                hits.append((b["t"], s, round(b["c"], 3), round((b["c"] / ah - 1) * 100, 1), int(b["v"])))
                break
for h in sorted(hits): print("AJ", *h)
