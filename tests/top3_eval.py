import yfinance as yf, pandas as pd
T = [("ATPC", 1.67, 1.52, [1.86, 1.96, 2.07]), ("MYND", 1.51, 1.34, [1.87, 2.08, 2.28]), ("RETO", 7.11, 6.29, [7.94, 8.49, 9.04])]
t0 = pd.Timestamp("2026-12-21 09:02", tz="America/New_York")
for s, e, st, tg in T:
    d = yf.Ticker(s).history(period="1d", interval="1m", prepost=True)
    f = d[d.index > t0]
    if f.empty: print(s, "no data"); continue
    fill = f[f["Low"] <= e]
    out = []
    if len(fill):
        ft = fill.index[0]; a = f[f.index >= ft]
        hit_stop = a[a["Low"] <= st]; ts = hit_stop.index[0] if len(hit_stop) else None
        for i, t in enumerate(tg):
            h = a[a["High"] >= t]; tt = h.index[0] if len(h) else None
            out.append((i + 1, tt.tz_convert("Asia/Riyadh").strftime("%H:%M") if tt is not None else "-", "قبل الوقف" if tt is not None and (ts is None or tt < ts) else ""))
        print(s, "تنفذ", ft.tz_convert("Asia/Riyadh").strftime("%H:%M"), "| وقف", ts.tz_convert("Asia/Riyadh").strftime("%H:%M") if ts is not None else "-", "| أهداف", out)
    else:
        print(s, "ما تنفذ")
    print("   hi", round(f["High"].max(), 3), f["High"].idxmax().tz_convert("Asia/Riyadh").strftime("%H:%M"), "lo", round(f["Low"].min(), 3), f["Low"].idxmin().tz_convert("Asia/Riyadh").strftime("%H:%M"), "last", round(f["Close"].iloc[-1], 3), "first", round(f["Open"].iloc[0], 3))
