import os, json, urllib.request, urllib.parse
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
def get(base, path, **q):
    url = base + path + ("?" + urllib.parse.urlencode(q) if q else "")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
    except Exception as e:
        return 0, str(e)
D = "https://data.alpaca.markets"
for base in ("https://paper-api.alpaca.markets", "https://api.alpaca.markets"):
    st, js = get(base, "/v2/options/contracts", underlying_symbols="SOFI", limit=5, expiration_date_gte="2026-06-01", expiration_date_lte="2026-06-30")
    print("contracts", base, st, (str(js)[:300]))
# historical option bars for a known OCC symbol format (SOFI 2026-06-18 C 10)
for sym in ("SOFI260618C00010000", "SOFI260619C00010000", "AAPL260619C00200000"):
    st, js = get(D, "/v1beta1/options/bars", symbols=sym, timeframe="1Day", start="2026-05-01", end="2026-06-20")
    print("bars", sym, st, str(js)[:300])
st, js = get(D, "/v1beta1/options/snapshots/SOFI", feed="indicative", limit=5)
print("chain snapshot indicative", st, str(js)[:400])
st, js = get(D, "/v1beta1/options/trades", symbols="AAPL260619C00200000", start="2026-06-01", end="2026-06-05", limit=5)
print("trades", st, str(js)[:300])
