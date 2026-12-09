import sys, importlib.util, pandas as pd, yfinance as yf
from zoneinfo import ZoneInfo
spec = importlib.util.spec_from_file_location("scanner", sys.argv[1])
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
sym, a, b = sys.argv[2], sys.argv[3], sys.argv[4]
R = ZoneInfo("Asia/Riyadh")
d1 = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
if isinstance(d1.columns, pd.MultiIndex): d1.columns = d1.columns.get_level_values(0)
d1 = d1.dropna(subset=["Close"]); d1.index = d1.index.tz_convert("UTC")
day = d1.index[-1].tz_convert(R).date()
for t in pd.date_range(pd.Timestamp(f"{day} {a}", tz=R), pd.Timestamp(f"{day} {b}", tz=R), freq="1min"):
    part = d1[d1.index <= t]
    _, d = S.to_bars(part)
    L, r, vx = S.pine_signals(d)
    L2, _, _ = S.pine_signals(d.iloc[:-1])
    lv = d.iloc[-1]
    print(t.strftime("%H:%M"), "bar", d.index[-1].tz_convert(R).strftime("%H:%M"), "C%.3f V%d" % (lv.Close, lv.Volume), "live-L", L, "closed-L", L2, "rsi %.0f vx %.1f" % (r, vx))
