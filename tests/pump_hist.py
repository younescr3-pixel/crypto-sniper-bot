"""تاريخ الانفجارات: الأيام اللي طار فيها السهم 30%+ ووش صار بعدها"""
import sys, yfinance as yf
sym = sys.argv[1]
t = yf.Ticker(sym)
d = t.history(period="2y", interval="1d", auto_adjust=False)
print("PH splits:", dict(t.splits.tail(5)) if len(t.splits) else "none")
d["pc"] = d["Close"].shift(1)
for i in range(1, len(d)):
    r = d.iloc[i]; pc = r["pc"]
    up = (r["High"] / pc - 1) * 100
    if up < 30: continue
    cl = (r["Close"] / pc - 1) * 100
    giveback = (r["High"] - r["Close"]) / (r["High"] - pc) * 100
    nx = d.iloc[i + 1:i + 6]
    n1 = (nx["Close"].iloc[0] / r["Close"] - 1) * 100 if len(nx) else float("nan")
    n5 = (nx["Close"].iloc[-1] / r["Close"] - 1) * 100 if len(nx) else float("nan")
    print(f"PH {d.index[i].date()} قمة +{up:.0f}% | إغلاق {cl:+.0f}% | رجّع {giveback:.0f}% من الطلعة | اليوم اللي بعده {n1:+.0f}% | بعد 5 أيام {n5:+.0f}% | حجم {r['Volume']/1e6:.1f}M")
