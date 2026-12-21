import yfinance as yf
for s in ["ATPC", "MYND", "RETO"]:
    d = yf.Ticker(s).history(period="1d", interval="1m", prepost=True)
    et = d.index.tz_convert("America/New_York"); m = et.hour * 60 + et.minute
    reg = d[(m >= 570) & (m < 960)]; ah = d[m >= 960]
    rc = float(reg["Close"].iloc[-1])
    if len(ah):
        print(s, "reg close", round(rc, 3), "| AH last", round(float(ah["Close"].iloc[-1]), 3), f"({(float(ah['Close'].iloc[-1]) / rc - 1) * 100:+.1f}%)", "| AH hi", round(float(ah["High"].max()), 3), "lo", round(float(ah["Low"].min()), 3), "| bars", len(ah), "| at", et[-1].strftime("%H:%M"))
    else:
        print(s, "reg close", round(rc, 3), "no AH")
