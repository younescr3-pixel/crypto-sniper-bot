"""الأسهم اللي تتحرك في الأفتر ماركت الحين (تحت 5$)"""
import importlib.util, sys, yfinance as yf, pandas as pd
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
syms = list(S.broad_list(yf)); print("universe", len(syms))
rows = []
for k in range(0, len(syms), 250):
    ch = syms[k:k + 250]
    try:
        d = yf.download(ch, period="1d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    except Exception as e:
        print("err", e); continue
    for s in ch:
        try: x = d[s].dropna(subset=["Close"])
        except Exception: continue
        if x.empty: continue
        et = x.index.tz_convert("America/New_York"); mm = et.hour * 60 + et.minute
        reg = x[(mm >= 570) & (mm < 960)]; ah = x[mm >= 960]
        if reg.empty or ah.empty: continue
        rc = float(reg["Close"].iloc[-1]); last = float(ah["Close"].iloc[-1]); hi = float(ah["High"].max())
        rows.append((s, rc, last, (last / rc - 1) * 100, (hi / rc - 1) * 100, len(ah)))
df = pd.DataFrame(rows, columns=["sym", "close", "now", "chg", "hi_chg", "bars"]).sort_values("chg", ascending=False)
print(df[df.chg >= 5].head(25).round(3).to_string(index=False))
