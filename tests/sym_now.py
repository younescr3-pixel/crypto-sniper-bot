"""لقطة سريعة لسهم: السيولة والقمة والدعم والأهداف"""
import sys, yfinance as yf, pandas as pd
sym = (sys.argv[1] if len(sys.argv) > 1 else "WFF").upper()
t = yf.Ticker(sym)
d = t.history(period="5d", interval="1m", prepost=True)
dd = t.history(period="3mo", interval="1d")
et = d.index.tz_convert("America/New_York")
today = et[-1].date()
td = d[et.date == today]; tet = td.index.tz_convert("America/New_York")
reg = td[(tet.hour * 60 + tet.minute) >= 570]
print("daily rows", len(dd))
if len(dd) >= 2: pc = float(dd["Close"].iloc[-2]) if dd.index[-1].date() == today else float(dd["Close"].iloc[-1])
else: pc = float(d["Open"].iloc[0])
print("sym", sym, "today", today, "prev close", pc)
print("daily last 8:\n", dd[["Open","High","Low","Close","Volume"]].tail(8).round(3))
print("avg vol 20d", int(dd["Volume"].iloc[-21:-1].mean()) if len(dd) > 1 else None)
print("days in 1m data:", sorted(set(et.date)))
p = float(td["Close"].iloc[-1]); hi = float(td["High"].max()); lo = float(td["Low"].min())
print(f"now {p} hi {hi} ({td['High'].idxmax().tz_convert('Asia/Riyadh'):%H:%M} RUH) lo {lo} chg {(p/pc-1)*100:+.1f}%")
v = reg if len(reg) else td
dol = float((v["Close"] * v["Volume"]).sum()); vw = float((v["Close"] * v["Volume"]).sum() / max(v["Volume"].sum(), 1))
print(f"regular vol {int(reg['Volume'].sum())} $ {dol/1e6:.2f}M vwap {vw:.3f}")
r5 = td.resample("5min").agg({"Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"}).dropna()
r5.index = r5.index.tz_convert("Asia/Riyadh")
print(r5.tail(30).round(3).to_string())
print("info:", {k: t.info.get(k) for k in ["floatShares","sharesOutstanding","shortPercentOfFloat","longName","exchange","ipoExpectedDate","firstTradeDateMilliseconds","sector","industry"]})
try:
    for n in (t.news or [])[:4]:
        c = n.get("content", n); print("news:", c.get("pubDate") or c.get("providerPublishTime"), c.get("title"))
except Exception as e: print("news err", e)
