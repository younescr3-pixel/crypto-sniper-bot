"""نعيد تشغيل البوت على بيانات سهم في وقت معيّن ونشوف وش كان بيرسل"""
import sys, importlib.util, pandas as pd, yfinance as yf
from zoneinfo import ZoneInfo
spec = importlib.util.spec_from_file_location("scanner", sys.argv[1])
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
_bb = S.box_break
def dbg(d, now, box):
    r = _bb(d, now, box); lv = d.iloc[-1]
    print("  box", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in box.items()}, "live O%.3f C%.3f V%d" % (lv.Open, lv.Close, lv.Volume), "->", bool(r))
    return r
S.box_break = dbg
sym, a, b = sys.argv[2], sys.argv[3], sys.argv[4]
R = ZoneInfo("Asia/Riyadh")
d1 = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
if isinstance(d1.columns, pd.MultiIndex): d1.columns = d1.columns.get_level_values(0)
d1 = d1.dropna(subset=["Close"]); d1.index = d1.index.tz_convert("UTC")
day = d1.index[-1].tz_convert(R).date()
t0 = pd.Timestamp(f"{day} {a}", tz=R); t1 = pd.Timestamp(f"{day} {b}", tz=R)
t = t0
while t <= t1:
    for sec in (40, 100, 160):
        now = (t + pd.Timedelta(seconds=sec)).to_pydatetime()
        part = d1[d1.index <= now - pd.Timedelta(seconds=sec % 60 + 1)] if False else d1[d1.index < pd.Timestamp(now).floor("1min") + pd.Timedelta(minutes=0)]
        part = d1[d1.index <= pd.Timestamp(now).floor("1min")]
        res = S.analyze(part, now)
        for k, s in res:
            if k in ("move", "spring"):
                print(pd.Timestamp(now).tz_convert(R).strftime("%H:%M:%S"), k, "box" if s.get("box") else "",
                      {x: round(s[x], 4) for x in ("price", "hi", "lo") if x in s}, "ext" if s.get("ext") else "")
    t += pd.Timedelta(minutes=3)
