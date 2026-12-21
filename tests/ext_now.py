"""إرسال قائمة الأفتر (آخر يوم تداول) + الليل (من 8 مساء لين الحين) الحين"""
import importlib.util, sys, yfinance as yf
from datetime import datetime, timedelta, timezone
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
NY = S.NY; now = datetime.now(NY)
prev = now.date()
while prev.weekday() >= 5 or prev == now.date() and now.hour < 20: prev -= timedelta(days=1)
if prev.weekday() >= 5: prev -= timedelta(days=prev.weekday() - 4)
syms = list(S.broad_list(yf)); print("universe", len(syms), "prev", prev)
ref = S.regular_closes(syms, prev)
ah = S.ext_movers(syms, datetime(prev.year, prev.month, prev.day, 16, 0, tzinfo=NY), datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY), "sip", ref, S.EX_AH_DOLLARS)
print("AH", len(ah))
st = {"hunter": {}, "watch": {}}
S.send_ext_list("ah", ah, st)
on = S.ext_movers(syms, datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY), datetime.now(timezone.utc) - timedelta(minutes=16), "boats", ref, S.EX_ON_DOLLARS)
print("ON", len(on))
S.send_ext_list("on", on, st)
for r in (ah or [])[:10]: print("ah", r)
for r in (on or [])[:10]: print("on", r)
