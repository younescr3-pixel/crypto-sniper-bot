"""إحصائية طرف الذيل: وين وصل الذيل فعلياً (نسبة التصحيح من الطلعة) قبل ما يرتد"""
import json, yfinance as yf, pandas as pd, numpy as np
A = [a for a in json.load(open("tests/alerts_eval.json")) if a["kind"] in ("🔻", "🟢", "🟢🟢", "✅", "🧱", "🌆يتحرك")]
syms = sorted({a["sym"] for a in A}); data = {}; daily = {}
for k in range(0, len(syms), 60):
    ch = syms[k:k+60]
    dl = yf.download(ch, start="2026-12-12", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    dd = yf.download(ch, period="3mo", interval="1d", group_by="ticker", progress=False, threads=True, auto_adjust=False)
    for s in ch:
        try: data[s] = dl[s].dropna(subset=["Close"])
        except Exception: pass
        try: daily[s] = dd[s].dropna(subset=["Close"])
        except Exception: pass
rows = []; seen = set()
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty: continue
    t0 = pd.Timestamp(a["ts"]); t0ny = t0.tz_convert("America/New_York")
    key = (a["sym"], str(t0ny.date()), "🧱" if a["kind"] == "🧱" else "dem")
    et = d.index.tz_convert("America/New_York"); mm = et.hour * 60 + et.minute
    today = et.date == t0ny.date()
    tday = d[today & (d.index <= t0)]; after = d[today & (d.index > t0)]
    prev = d[(et.date < t0ny.date()) & (mm >= 570) & (mm < 960)]
    if len(tday) < 3 or len(after) < 5 or not len(prev): continue
    m0 = t0ny.hour * 60 + t0ny.minute
    ses = "بريماركت" if m0 < 570 else ("السوق" if m0 < 960 else "أفتر")
    if a["kind"] == "🧱":
        dd = daily.get(a["sym"]);
        if dd is None: continue
        dd = dd[dd.index.date < t0ny.date()]
        if len(dd) < 20: continue
        lows = dd["Low"].astype(float).iloc[-20:]; p = a["p"]
        lvl = None
        for L in (float(lows.iloc[-5:].min()), float(lows.iloc[-1])):
            if L * 1.01 <= p <= L * 1.06 and int(((lows >= L*.98) & (lows <= L*1.02)).sum()) >= 2: lvl = L; break
        if not lvl: continue
        # الذيل = أقل نقطة قبل ما يرتد +5% منها (أو آخر اليوم)
        lo = np.inf; wick = None
        for t, r in after.iterrows():
            lo = min(lo, float(r["Low"]))
            if float(r["High"]) >= lo * 1.05: wick = lo; break
        bounced = wick is not None
        wick = wick if bounced else lo
        rows.append(dict(kind="🧱", sym=a["sym"], ses=ses, ret=(wick / lvl - 1) * 100, bounced=bounced))
        continue
    if key in seen: continue
    seen.add(key)
    if a["kind"] == "🌆يتحرك":
        reg = d[today & (mm >= 570) & (mm < 960)]
        ah = tday[(tday.index.tz_convert("America/New_York").hour * 60 + tday.index.tz_convert("America/New_York").minute) >= 960]
        if not len(reg) or not len(ah): continue
        base0 = float(reg["Close"].iloc[-1]); src = ah; kind = "🌆"
    else:
        base0 = float(prev["Close"].iloc[-1]); src = tday; kind = "طلب"
    hi_t = src["High"].idxmax(); hi = float(src["High"].max())
    before = src[src.index < hi_t]
    base = min(base0, float(before["Low"].min()) if len(before) else base0); rng = hi - base
    if rng <= 0: continue
    lo = np.inf; wick = None
    for t, r in after.iterrows():
        if float(r["High"]) > hi * 1.002 and lo == np.inf: break
        lo = min(lo, float(r["Low"]))
        if float(r["High"]) >= lo * 1.05 and lo < np.inf: wick = lo; break
    bounced = wick is not None
    if lo == np.inf: continue
    wick = wick if bounced else lo
    rows.append(dict(kind=kind, sym=a["sym"], ses=ses, ret=(hi - wick) / rng * 100, bounced=bounced))
df = pd.DataFrame(rows)
print("=== تنبيهات الطلب (🔻🟢🟢🟢✅) — طرف الذيل كنسبة تصحيح من الطلعة ===")
g = df[df.kind == "طلب"]
bins = [-1, 23.6, 38.2, 50, 61.8, 78.6, 100, 1e9]
lab = ["أقل من 23.6%", "23.6-38.2%", "38.2-50%", "50-61.8%", "61.8-78.6%", "78.6-100% (لين بداية الطلعة)", "كسر تحت بداية الطلعة"]
for ses_name, gg in [("الكل", g)] + list(g.groupby("ses")):
    c = pd.cut(gg.ret, bins, labels=lab)
    tab = pd.DataFrame({"عدد": c.value_counts().reindex(lab), "ارتد": gg[gg.bounced].assign(c=pd.cut(gg[gg.bounced].ret, bins, labels=lab)).c.value_counts().reindex(lab)}).fillna(0).astype(int)
    print(f"\n-- {ses_name} (n={len(gg)}, وسيط {gg.ret.median():.0f}%, ارتد {gg.bounced.sum()}) --"); print(tab.to_string())
print("\n=== 🧱 — طرف الذيل مقارنة بالدعم (%) ===")
b = df[df.kind == "🧱"]
if len(b):
    bins2 = [-100, -6, -4, -2, 0, 2, 4, 100]; lab2 = ["تحت -6%", "-6 إلى -4%", "-4 إلى -2%", "-2 إلى 0%", "0 إلى +2%", "+2 إلى +4%", "فوق +4% (ما وصل)"]
    print(f"n={len(b)} وسيط {b.ret.median():.1f}% ارتد {b.bounced.sum()}")
    print(pd.DataFrame({"عدد": pd.cut(b.ret, bins2, labels=lab2).value_counts().reindex(lab2)}).to_string())
print("\n=== 🌆 الأفتر ===")
h = df[df.kind == "🌆"]
if len(h): print(h.round(1).to_string(index=False))
print("\n=== تفاصيل الطلب ===")
print(g.sort_values("ret").round(1).to_string(index=False))
