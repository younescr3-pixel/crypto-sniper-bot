import sys, pandas as pd, yfinance as yf
from zoneinfo import ZoneInfo
R = ZoneInfo("Asia/Riyadh")
for sym in sys.argv[1:]:
    d = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
    if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
    d = d.dropna(subset=["Close"]); d.index = d.index.tz_convert(R)
    print(f"===== {sym}")
    print(d.groupby(d.index.date).agg(n=("Close","size"), first=("Close", lambda x: x.index[0].strftime("%H:%M")),
          last=("Close", lambda x: x.index[-1].strftime("%H:%M")), lo=("Low","min"), hi=("High","max"), vol=("Volume","sum")).to_string())
    t = d[d.index.date == d.index[-1].date()]
    b = t.resample("15min").agg({"Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"}).dropna()
    for ts, r in b.iterrows():
        print(f"{ts:%H:%M} O{r.Open:.3f} H{r.High:.3f} L{r.Low:.3f} C{r.Close:.3f} V{int(r.Volume)}")
