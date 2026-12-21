import yfinance as yf
d = yf.Ticker("FLD").history(period="1d", interval="1m", prepost=True)
d.index = d.index.tz_convert("Asia/Riyadh")
i0 = d.index[d["High"] >= 0.19][0]; x = d[(d.index >= i0 - __import__("pandas").Timedelta(minutes=12)) & (d.index <= i0 + __import__("pandas").Timedelta(minutes=20))]
print(x[["Open","High","Low","Close"]].round(4).to_string())
et = d.index.tz_convert("America/New_York"); m = et.hour*60+et.minute
reg = d[(m>=570)&(m<960)]; print("reg close", reg["Close"].iloc[-1], "day low", d["Low"].min())
