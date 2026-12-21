import yfinance as yf, sys
for s in ["CLDI", "VRAX", "ATPC"]:
    d = yf.Ticker(s).history(period="1d", interval="1m", prepost=True)
    et = d.index.tz_convert("America/New_York")
    reg = d[(et.hour * 60 + et.minute >= 570) & (et.hour * 60 + et.minute < 960)]
    print(s, "last", round(float(d["Close"].iloc[-1]), 4), "regclose", round(float(reg["Close"].iloc[-1]), 4), "day lo/hi", round(float(d["Low"].min()), 4), round(float(d["High"].max()), 4), "at", et[-1].strftime("%H:%M"))
    v = d[(d.index.tz_convert("Asia/Riyadh").strftime("%H:%M") >= "20:30") & (d.index.tz_convert("Asia/Riyadh").strftime("%H:%M") <= "21:59")] if s == "VRAX" else None
    if v is not None and len(v): print("VRAX 20:30-22:00 RUH hi/lo", round(float(v["High"].max()), 4), round(float(v["Low"].min()), 4))
