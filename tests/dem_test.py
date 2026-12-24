import importlib.util, sys, pandas as pd
from datetime import datetime, timezone
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import yfinance as yf
sent = []; sc.send = lambda t, b, **k: sent.append(t)
logs = []; sc.log = lambda m: logs.append(m)
for sym in sys.argv[1:]:
    d = yf.Ticker(sym).history(period="2d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
    d.index = d.index.tz_convert("UTC")
    et = d.index.tz_convert("America/New_York")
    t = d[et.date == et[-1].date()]
    print("DT", sym, "bars today", len(t), "first", t.index[0] if len(t) else None, "last", d.index[-1], "hi", round(float(t["High"].max()), 4) if len(t) else None)
    st = {"hunter": {}, "watch": {}, "neg": {}}
    # تتبع أي شرط يوقفه
    import inspect
    src = inspect.getsource(sc.check_demand)
    r = sc.check_demand(yf, st, sym, d, datetime.now(timezone.utc))
    print("DT", sym, "result", r, sent[-1] if sent else "")
