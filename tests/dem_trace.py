import importlib.util, sys, inspect
from datetime import datetime, timezone
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
import yfinance as yf
sc.send = lambda t, b, **k: print("DX SENT", t); sc.log = lambda m: None
code = sc.check_demand.__code__; src, start = inspect.getsourcelines(sc.check_demand)
for sym in sys.argv[1:]:
    d = yf.Ticker(sym).history(period="2d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
    d.index = d.index.tz_convert("UTC")
    last = [None]
    def tr(frame, ev, arg):
        if frame.f_code is code:
            if ev == "line": last[0] = frame.f_lineno
            if ev == "return": print("DX", sym, "returned at line", last[0], "→", src[last[0] - start].strip()[:110], "| prev:", src[last[0] - start - 1].strip()[:110])
            return tr
        return None
    sys.settrace(lambda f, e, a: tr if f.f_code is code else None)
    sc.check_demand(yf, {"hunter": {}, "watch": {}, "neg": {}}, sym, d, datetime.now(timezone.utc))
    sys.settrace(None)
