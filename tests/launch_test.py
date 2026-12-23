import importlib.util, sys, pandas as pd
from datetime import timedelta
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import yfinance as yf
sent = []
sc.send = lambda t, b, **k: sent.append((t, b))
sym = sys.argv[1] if len(sys.argv) > 1 else "RGP"
d = yf.Ticker(sym).history(period="2d", interval="1m", prepost=True, auto_adjust=False)
d.index = d.index.tz_convert("UTC")
print(d.loc["2026-12-23 20:58":"2026-12-23 21:12", ["Open","High","Low","Close"]].round(3).to_string())
for mins in range(1, 9):
    now = pd.Timestamp("2026-12-23 21:05:00", tz="UTC") + timedelta(minutes=mins, seconds=20)
    st = {"hunter": {}, "watch": {}}
    r = sc.check_launch(yf, st, sym, d[d.index <= now], now.to_pydatetime())
    print("LT", now, r)
for t, b in sent[:1]:
    print("LT", t); print(b)
