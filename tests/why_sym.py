import sys, importlib.util, pandas as pd, yfinance as yf, numpy as np
from zoneinfo import ZoneInfo
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
sym = sys.argv[1]; R = ZoneInfo("Asia/Riyadh")
uni = S.broad_list(yf)
print("in universe:", sym in uni, "| universe size", len(uni), "| shares:", S._cache.get("shares", {}).get(sym))
try:
    _i = S.yf.Ticker(sym).info if hasattr(S, "yf") else __import__("yfinance").Ticker(sym).info
    print("info avgvol3m:", _i.get("averageDailyVolume3Month"), "| avgvol10d:", _i.get("averageDailyVolume10Day"), "| mcap:", _i.get("marketCap"), "| float:", _i.get("floatShares"), "| exch:", _i.get("exchange"), "| type:", _i.get("quoteType"))
except Exception as e:
    print("info fail", e)
info = yf.Ticker(sym).fast_info
print("last price", info.get("lastPrice"), "prev close", info.get("previousClose"))
d1 = yf.download(sym, period="2d", interval="1m", prepost=True, progress=False, auto_adjust=False)
if isinstance(d1.columns, pd.MultiIndex): d1.columns = d1.columns.get_level_values(0)
d1 = d1.dropna(subset=["Close"])
d1.index = d1.index.tz_convert(R)
print(d1.tail(1))
t = d1[d1.index.date == d1.index[-1].date()]
print("today bars", len(t), "first", t.index[0] if len(t) else None)
for ix, r in t.iterrows():
    if ix.minute % 5 == 0:
        print(ix.strftime("%H:%M"), f"O{r.Open:.3f} H{r.High:.3f} L{r.Low:.3f} C{r.Close:.3f} V{int(r.Volume)}")
dd = yf.download(sym, period="1y", interval="1d", progress=False, auto_adjust=False)
if isinstance(dd.columns, pd.MultiIndex): dd.columns = dd.columns.get_level_values(0)
dd = dd.dropna()
h, c, v = dd.High.values, dd.Close.values, dd.Volume.values
print("from_high %.0f%%" % ((c[-1] / h[-250:].max() - 1) * 100), "prior_run", any(h[j] / c[j-1] >= 1.5 for j in range(max(1, len(c)-120), len(c))), "rv_prev %.1f" % (v[-1] / np.mean(v[-21:-1])))
print(dd.tail(6)[["Open","High","Low","Close","Volume"]])
