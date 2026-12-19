"""قياس الأسبوع على أوامر البوت الحقيقية (نعيد حساب أرقام كل تنبيه وقت وصوله)"""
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
BUDGET = 267.0
def sim(after, orders, stop, t1, t2):
    """orders=[(price, weight)] → يرجع (نفذ؟, نتيجة, ربح%) — نبيع الكل عند الهدف 1 أو الوقف أو آخر اليوم"""
    filled = []; res = None
    for _, r in after.iterrows():
        for i, (px, w) in enumerate(orders):
            if i not in [f[0] for f in filled] and r["Low"] <= px:
                filled.append((i, px, w))
        if filled:
            avg = sum(px * w for _, px, w in filled) / sum(w for *_, w in filled)
            if r["Low"] <= stop: res = ("وقف", stop); break
            if r["High"] >= t1:
                res = ("هدف1", t1); hit2 = r["High"] >= t2; break
    if not filled: return dict(fill=0, res="ما تنفذ", pnl=0.0, frac=0.0, t2=False)
    wsum = sum(w for *_, w in filled); avg = sum(px * w for _, px, w in filled) / wsum
    if res is None: res = ("آخر اليوم", float(after["Close"].iloc[-1]))
    t2hit = bool((after["High"] >= t2).any())
    return dict(fill=1, res=res[0], pnl=(res[1] / avg - 1) * 100, frac=wsum, t2=t2hit)
rows = []
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty: continue
    t0 = pd.Timestamp(a["ts"]); t0ny = t0.tz_convert("America/New_York")
    et = d.index.tz_convert("America/New_York"); mm = et.hour * 60 + et.minute
    today = et.date == t0ny.date()
    tday = d[today & (d.index <= t0)]; after = d[today & (d.index > t0)]
    prev = d[(et.date < t0ny.date()) & (mm >= 570) & (mm < 960)]
    if len(tday) < 3 or len(after) < 3 or not len(prev): continue
    pc = float(prev["Close"].iloc[-1]); p = a["p"] or float(tday["Close"].iloc[-1])
    k = a["kind"]
    if k == "🌆يتحرك":
        reg = d[today & (mm >= 570) & (mm < 960) & (d.index <= t0)]; ah = tday[(tday.index.tz_convert("America/New_York").hour * 60 + tday.index.tz_convert("America/New_York").minute) >= 960]
        if not len(reg) or not len(ah): continue
        rc = float(reg["Close"].iloc[-1]); hi = float(ah["High"].max())
        base = min(rc, float(ah.loc[:ah["High"].idxmax(), "Low"].min())); rng = hi - base
        w1, w2 = hi - rng * 0.5, hi - rng * 0.618
        r = sim(after, [(w1, .5), (w2, .5)], w2 * 0.95, hi, hi + rng * 0.272)
    elif k == "🧱":
        dd = daily.get(a["sym"])
        if dd is None: continue
        dd = dd[dd.index.date < t0ny.date()]
        if len(dd) < 20: continue
        lows = dd["Low"].astype(float).iloc[-20:]
        best = None
        for lvl in (float(lows.iloc[-5:].min()), float(lows.iloc[-1])):
            if not (lvl * 1.01 <= p <= lvl * 1.06): continue
            tc = int(((lows >= lvl * 0.98) & (lows <= lvl * 1.02)).sum())
            if tc >= 2 and (best is None or tc > best[1]): best = (lvl, tc)
        if not best: continue
        lvl = best[0]; o1, o2 = lvl * 1.005, lvl * 0.985; avg = (o1 + o2) / 2
        r = sim(after, [(o1, .5), (o2, .5)], lvl * 0.96, avg * 1.06, avg * 1.12)
    else:
        hi_t = tday["High"].idxmax(); hi = float(tday["High"].max())
        before = tday[tday.index < hi_t]
        base = min(pc, float(before["Low"].min()) if len(before) else pc); rng = hi - base
        if rng <= 0: continue
        t1, t2 = hi - 0.236 * rng, hi
        if k == "🔻":
            l1, l2, l3 = hi - .382 * rng, hi - .5 * rng, hi - .618 * rng
            r = sim(after, [(l1, 1/3), (l2, 1/3), (l3, 1/3)], l3 * 0.97, t1, t2)
        elif k in ("🟢", "🟢🟢"):
            lim = min(hi - .5 * rng, p) * 1.005
            r = sim(after, [(lim, 1)], (hi - .618 * rng) * 0.98, t1, t2)
        elif k == "✅":
            r = sim(after, [(p * 1.001, 1)], hi - .786 * rng, t1, t2)
    m0 = t0ny.hour * 60 + t0ny.minute
    reg_hours = 570 <= m0 < 960
    usd = BUDGET * r["frac"] * r["pnl"] / 100
    fee = 0 if reg_hours else (4.57 if r["fill"] else 0)
    rows.append(dict(kind=k, sym=a["sym"], day=str(t0ny.date())[5:], ses="بريماركت" if m0 < 570 else ("السوق" if m0 < 960 else "أفتر"),
                     p=p, fill=r["fill"], res=r["res"], pnl=r["pnl"], t2=r["t2"], usd=usd - fee, usd_gross=usd))
df = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print("=== على أوامر البوت الحقيقية (بيع عند الهدف 1 أو الوقف أو آخر اليوم) — 267$ لكل صفقة ===")
for k, g in df.groupby("kind"):
    f = g[g.fill == 1]; w = (f.res == "هدف1").sum(); l = (f.res == "وقف").sum(); e = (f.res == "آخر اليوم").sum()
    print(f"{k}: تنبيهات {len(g)} | تنفذ {len(f)} ({len(f)/len(g)*100:.0f}%) | هدف1 {w} | وقف {l} | آخر اليوم {e} | نجاح {w/max(w+l,1)*100:.0f}% | وصل الهدف2 {int(f.t2.sum())} | متوسط الصفقة {f.pnl.mean():+.1f}% | الصافي ${g.usd.sum():+.0f} (قبل الرسوم ${g.usd_gross.sum():+.0f})")
print("\n=== × الجلسة ===")
for (k, s), g in df.groupby(["kind", "ses"]):
    f = g[g.fill == 1]; w = (f.res == "هدف1").sum(); l = (f.res == "وقف").sum()
    print(f"{k} {s}: n={len(g)} تنفذ {len(f)} | هدف1 {w} وقف {l} | متوسط {f.pnl.mean() if len(f) else 0:+.1f}% | الصافي ${g.usd.sum():+.0f}")
print("\nالمجموع الصافي $", round(df.usd.sum(), 1), "| قبل الرسوم $", round(df.usd_gross.sum(), 1))
print(df.sort_values("usd", ascending=False).round(1).to_string(index=False))
