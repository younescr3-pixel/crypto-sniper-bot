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
_, dd = S.to_bars(d1[d1.index < t0.tz_convert("UTC")])
print("last bar before:", dd.index[-1].tz_convert(R), len(dd))
for W in (3, 5, 8, 10, 12, 15):
    hi, lo, n = 0, 9e9, 0
    for i in range(len(dd) - 1, -1, -1):
        hh, ll = max(hi, dd.High.iloc[i]), min(lo, dd.Low.iloc[i])
        if (hh / ll - 1) * 100 > W: break
        hi, lo, n = hh, ll, n + 1
    seg = dd.iloc[-n:] if n else dd.iloc[-1:]
    print(f"W{W}%: {n} bars ({n*3/60:.1f}h) hi {hi:.4f} lo {lo:.4f} from {seg.index[0].tz_convert(R)} avgRange {(seg.High-seg.Low).mean():.4f} vol {seg.Volume.mean():.0f}")
t = t0
while t <= t1:
    for sec in (40, 100, 160):
        now = (t + pd.Timedelta(seconds=sec)).to_pydatetime()
        part = d1[d1.index <= now - pd.Timedelta(seconds=sec % 60 + 1)] if False else d1[d1.index < pd.Timestamp(now).floor("1min") + pd.Timedelta(minutes=0)]
        part = d1[d1.index <= pd.Timestamp(now).floor("1min")]
        res = S.analyze(part, now)
        _, d3 = S.to_bars(part); b3 = d3.iloc[-31:-1]
        pa = float(S.atr(d3.iloc[:-1], 14).iloc[-1]); l3 = d3.iloc[-1]; rg = max(l3.High - l3.Low, 1e-4)
        bm = part[(part.index >= b3.index[0]) & (part.index < d3.index[-1])]
        print("   rg %.3f atr %.3f need>%.3f pos %.2f act_base %.1f ref_vol %.0f" % (rg, pa, pa * 1.3, (l3.Close - l3.Low) / rg, len(bm) / max(len(b3) * 3 / 6, 1), d3.Volume.iloc[:-1].iloc[-20:].mean()))
        _, dd = S.to_bars(part)
        lv = dd.iloc[-1]; base = dd.iloc[-31:-1]
        print(pd.Timestamp(now).tz_convert(R).strftime("%H:%M:%S"), "live O%.3f H%.3f L%.3f C%.3f V%d | base hi %.3f | 1m bars in last 6m %d" % (lv.Open, lv.High, lv.Low, lv.Close, lv.Volume, base.High.max(), (part.index > part.index[-1] - pd.Timedelta(minutes=6)).sum()))
        for k, s in res:
            if k in ("move", "spring"):
                print(pd.Timestamp(now).tz_convert(R).strftime("%H:%M:%S"), k, "box" if s.get("box") else "",
                      {x: round(s[x], 4) for x in ("price", "hi", "lo") if x in s}, "ext" if s.get("ext") else "")
    t += pd.Timedelta(minutes=3)
