import os, json, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
K, S = os.environ.get("ALPACA_KEY", ""), os.environ.get("ALPACA_SECRET", "")
print("keys present:", bool(K), bool(S), "key len", len(K), "secret len", len(S))
H = {"APCA-API-KEY-ID": K, "APCA-API-SECRET-KEY": S}
R = ZoneInfo("Asia/Riyadh")
def get(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())
syms = ["CRE", "NTHI", "AAPL"]
start = (datetime.now(timezone.utc) - timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
try:
    bars, tok = {}, None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": "1Min", "start": start, "limit": 10000, "feed": "iex"}
        if tok: p["page_token"] = tok
        d = get("https://data.alpaca.markets/v2/stocks/bars", p)
        for s, b in (d.get("bars") or {}).items(): bars.setdefault(s, []).extend(b)
        tok = d.get("next_page_token")
        if not tok: break
    for s in syms:
        b = bars.get(s, [])
        print(f"== {s}: {len(b)} bars")
        hours = {}
        for x in b:
            t = datetime.fromisoformat(x["t"].replace("Z", "+00:00")).astimezone(R)
            k = t.strftime("%H:00"); hours.setdefault(k, [0, 0, None, None]); h = hours[k]
            h[0] += 1; h[1] += x["v"]; h[2] = x["l"] if h[2] is None else min(h[2], x["l"]); h[3] = max(h[3] or 0, x["h"])
        for k in sorted(hours): print(f"  {k} الرياض  bars={hours[k][0]} vol={hours[k][1]} lo={hours[k][2]} hi={hours[k][3]}")
except Exception as e:
    print("bars error:", e)
try:
    d = get("https://data.alpaca.markets/v2/stocks/snapshots", {"symbols": ",".join(syms), "feed": "iex"})
    for s, v in d.items(): print("snapshot", s, "last", (v.get("latestTrade") or {}).get("p"), "minuteBar", v.get("minuteBar"))
except Exception as e:
    print("snapshot error:", e)
try:
    d = get("https://data.alpaca.markets/v1beta1/news", {"symbols": "CRE,NTHI", "limit": 3})
    for n in d.get("news", []): print("news", n["created_at"], n["symbols"], n["headline"][:90])
except Exception as e:
    print("news error:", e)
