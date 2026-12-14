import importlib.util, yfinance as yf, traceback, sys
from datetime import datetime, timezone
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
S.send = lambda t, m, **k: print("SEND:", t)
syms = sys.argv[1:]
data = yf.download(syms, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, auto_adjust=False)
for s in syms:
    d = S.get_frame(data, s, len(syms)).dropna(subset=["Close"])
    now = datetime.now(timezone.utc)
    print(s, "last bar age(s):", (now - d.index[-1].to_pydatetime()).total_seconds())
    for f in ("check_ah", "check_cand", "check_demand", "check_liq"):
        st = {"hunter": {"cand": {"day": str(datetime.now(S.NY).date()), "list": {}}}, "watch": {}}
        try:
            print("  ", f, getattr(S, f)(yf, st, s, d, now))
        except Exception:
            print("  ", f, "EXC", traceback.format_exc().splitlines()[-3:])
