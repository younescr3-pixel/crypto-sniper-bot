import sys, importlib.util
from datetime import datetime, timedelta
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
import yfinance as yf
S.send = lambda t, m, **k: print("\n>>", t, "\n" + m, "\n   buttons:", [a[0] for a in (k.get("actions") or [])])
syms = S.broad_list(yf); print("universe", len(syms))
NY = S.NY
today = datetime.now(NY).date()
prev = today - timedelta(days=3 if today.weekday() == 0 else 1)
# أفتر ماركت أمس + ليلة أمس
ref = S.regular_closes(syms, prev); print("closes", len(ref))
ah = S.ext_movers(syms, datetime(prev.year, prev.month, prev.day, 16, 0, tzinfo=NY), datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY), "sip", ref, S.EX_AH_DOLLARS)
S.send_ext_list("ah", ah, {"hunter": {}})
on = S.ext_movers(syms, datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY), datetime(today.year, today.month, today.day, 4, 0, tzinfo=NY), "boats", ref, S.EX_ON_DOLLARS)
S.send_ext_list("on", on, {"hunter": {}})
