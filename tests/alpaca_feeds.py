"""نجرب وش البيانات اللي يعطيها مفتاح Alpaca: الليل (boats/overnight) والأفتر والبريماركت"""
import os, json, urllib.request, urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
def get(path, **q):
    url = "https://data.alpaca.markets" + path + "?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
    except Exception as e:
        return 0, str(e)
syms = "AAPL,TSLA,NXL,JUNS,RCT,SOUN"
now = datetime.now(NY)
# الليلة اللي فاتت: من 8 مساءً أمس إلى 4 فجر اليوم (نيويورك)
d = now.date() if now.hour >= 4 else (now - timedelta(days=1)).date()
start = datetime(d.year, d.month, d.day, 4, tzinfo=NY) - timedelta(hours=8)
end = datetime(d.year, d.month, d.day, 4, tzinfo=NY)
fmt = lambda t: t.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
print("night window", start, "->", end)
for feed in ("boats", "overnight", "iex", "sip"):
    st, js = get("/v2/stocks/bars", symbols=syms, timeframe="1Min", start=fmt(start), end=fmt(end), feed=feed, limit=10000)
    if st == 200:
        cnt = {k: len(v) for k, v in js.get("bars", {}).items()}
        print(f"NIGHT bars feed={feed}: OK", cnt)
        for k, v in list(js.get("bars", {}).items())[:2]:
            print("   sample", k, v[:2])
    else:
        print(f"NIGHT bars feed={feed}: HTTP {st} {js}")
# الأفتر ماركت أمس 16:00-20:00
a_s = datetime(start.year, start.month, start.day, 16, tzinfo=NY); a_e = a_s + timedelta(hours=4)
for feed in ("iex", "sip", "boats"):
    st, js = get("/v2/stocks/bars", symbols=syms, timeframe="1Min", start=fmt(a_s), end=fmt(a_e), feed=feed, limit=10000)
    print(f"AFTER bars feed={feed}:", ("OK " + str({k: len(v) for k, v in js.get('bars', {}).items()})) if st == 200 else f"HTTP {st} {js}")
# آخر صفقة لحظية
for feed in ("boats", "overnight", "iex", "sip"):
    st, js = get("/v2/stocks/snapshots", symbols=syms, feed=feed)
    if st == 200:
        print(f"SNAPSHOT feed={feed}: OK", {k: (v.get('latestTrade') or {}).get('t') for k, v in js.items()})
    else:
        print(f"SNAPSHOT feed={feed}: HTTP {st} {js}")
