"""أخبار أسهم محددة آخر 3 أيام (قراءة بس)"""
import json, os, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
H = {"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")}
for s in ("CDT", "JWEL", "SGLY", "POAS"):
    q = {"symbols": s, "limit": 8, "start": (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), "sort": "desc"}
    try:
        r = urllib.request.urlopen(urllib.request.Request("https://data.alpaca.markets/v1beta1/news?" + urllib.parse.urlencode(q), headers=H), timeout=30)
        for n in json.load(r)["news"]:
            print("NW", s, "BZ", n["created_at"], n["headline"], "|", (n.get("summary") or "")[:250], "|", n.get("url"), len(n["symbols"]))
    except Exception as e: print("NW", s, "ERR", e)
    try:
        import yfinance as yf
        t = yf.Ticker(s)
        print("NW", s, "NAME", (t.info or {}).get("longName"))
        for n in (t.news or [])[:6]:
            c = n.get("content") or n
            print("NW", s, "YH", c.get("pubDate"), c.get("title"), "|", (c.get("summary") or "")[:250], "|", (c.get("canonicalUrl") or {}).get("url"))
    except Exception as e: print("NW", s, "YERR", e)
