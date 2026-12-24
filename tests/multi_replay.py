import importlib.util, sys, pandas as pd
from datetime import timedelta
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import yfinance as yf
sent = []; sc.send = lambda t, b, **k: sent.append(t); sc.log = lambda m: None
syms = sys.argv[1:]
data = yf.download(syms, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, auto_adjust=False)
for s in syms:
    d = data[s].dropna(subset=["Close"]); d.index = d.index.tz_convert("UTC")
    st = {"hunter": {}, "watch": {}, "neg": {}}
    hits = []
    for k in range(0, 40, 1):
        now = pd.Timestamp("2026-12-24 15:48:30", tz="UTC") + timedelta(minutes=k)
        n0 = len(sent)
        sc.check_demand(yf, st, s, d[d.index <= now], now.to_pydatetime())
        if len(sent) > n0: hits.append((now.strftime("%H:%M"), sent[-1]))
    print("MR", s, "last", d.index[-1], hits[:2])
