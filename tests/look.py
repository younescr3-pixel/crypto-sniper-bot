import sys, pandas as pd, yfinance as yf
from zoneinfo import ZoneInfo
R = ZoneInfo("Asia/Riyadh")
sym, a, b = sys.argv[1], sys.argv[2], sys.argv[3]          # HH:MM الرياض
d = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
d.index = d.index.tz_convert(R)
t = d.between_time(a, b)
avg = t["Volume"].rolling(30, min_periods=5).mean().shift()
for ts, r in t.iterrows():
    vx = r.Volume / avg.loc[ts] if avg.loc[ts] and avg.loc[ts] > 0 else 0
    print(f"{ts:%H:%M} O{r.Open:.3f} H{r.High:.3f} L{r.Low:.3f} C{r.Close:.3f} V{int(r.Volume):>7} x{vx:4.1f} ${int(r.Volume*r.Close):>7}")
