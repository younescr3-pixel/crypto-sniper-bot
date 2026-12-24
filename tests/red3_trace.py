import importlib.util, sys, inspect, pandas as pd
from datetime import timedelta
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import yfinance as yf
sc.send = lambda t, b, **k: print("RX SENT", t); sc.log = lambda m: None
code = sc.check_red3.__code__; src, start = inspect.getsourcelines(sc.check_red3)
sym = sys.argv[1]
d = yf.Ticker(sym).history(period="2d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
d.index = d.index.tz_convert("UTC")
from collections import Counter
C = Counter()
for k in range(0, 60, 2):
    now = pd.Timestamp(sys.argv[2] if len(sys.argv) > 2 else "2026-12-24 14:30:30", tz="UTC") + timedelta(minutes=k)
    last = [None]
    def tr(frame, ev, arg):
        if ev == "line": last[0] = frame.f_lineno
        if ev == "return": C[src[last[0] - start - 1].strip()[:90]] += 1
        return tr
    sys.settrace(lambda f, e, a: tr if f.f_code is code else None)
    sc.check_demand(yf, {"hunter": {}, "watch": {}, "neg": {}}, sym, d[d.index <= now], now.to_pydatetime())
    sys.settrace(None)
for k, v in C.most_common(): print("RX", v, k)
