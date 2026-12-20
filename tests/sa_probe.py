import yfinance as yf, datetime as dt, pandas as pd
syms = []
try:
    from yfinance import EquityQuery
    for off in range(0, 500, 250):
        r = yf.screen(EquityQuery("eq", ["exchange", "SAU"]), size=250, offset=off)
        q = r.get("quotes", [])
        syms += [x["symbol"] for x in q]
        if len(q) < 250: break
except Exception as e:
    print("screen err", e)
print("screen syms", len(syms), syms[:10])
d = yf.download(["1120.SR", "2222.SR", "4030.SR"], period="1d", interval="1m", progress=False, group_by="ticker")
for s in ["1120.SR", "2222.SR", "4030.SR"]:
    x = d[s].dropna()
    print(s, len(x), x.index[-1] if len(x) else None, "now", dt.datetime.now(dt.timezone.utc))
