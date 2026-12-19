"""تقييم أسبوعي: كل نوع تنبيه × الجلسة"""
import json, yfinance as yf, pandas as pd
from collections import defaultdict
A = json.load(open("tests/alerts_eval.json"))
syms = sorted({a["sym"] for a in A}); data = {}
for k in range(0, len(syms), 60):
    ch = syms[k:k+60]
    dl = yf.download(ch, start="2026-12-14", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    for s in ch:
        try: data[s] = dl[s].dropna(subset=["Close"])
        except Exception: pass
def first_hit(day, up, dn):
    for _, r in day.iterrows():
        if r["Low"] <= dn: return "L"
        if r["High"] >= up: return "W"
    return "-"
rows = []
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty: continue
    t0 = pd.Timestamp(a["ts"]); t0ny = t0.tz_convert("America/New_York")
    et = d.index.tz_convert("America/New_York")
    day = d[(et.date == t0ny.date()) & (d.index > t0)]
    if len(day) < 5: continue
    p = a["p"] or float(d[d.index <= t0]["Close"].iloc[-1])
    m = t0ny.hour * 60 + t0ny.minute
    ses = "بريماركت" if m < 570 else ("السوق" if m < 960 else "أفتر")
    r5 = first_hit(day, p * 1.05, p * 0.95); r10 = first_hit(day, p * 1.10, p * 0.95)
    lim = p * 0.97; hit = day[day["Low"] <= lim]
    if len(hit): rl = first_hit(day[day.index > hit.index[0]], lim * 1.05, lim * 0.95)
    else: rl = "NF"
    rows.append(dict(kind=a["kind"], sym=a["sym"], day=str(t0ny.date())[5:], ses=ses, p=p, r5=r5, r10=r10, rl=rl,
                     up=(day["High"].max()/p-1)*100, dn=(day["Low"].min()/p-1)*100, cl=(day["Close"].iloc[-1]/p-1)*100))
df = pd.DataFrame(rows)
def summ(g):
    w, l = (g.r5=="W").sum(), (g.r5=="L").sum(); w10 = (g.r10=="W").sum()
    lw, ll, lnf = (g.rl=="W").sum(), (g.rl=="L").sum(), (g.rl=="NF").sum()
    return f"n={len(g)} | +5قبل-5: {w}/{l} ({w/max(w+l,1)*100:.0f}%) | +10قبل-5: {w10} | ليمت-3%: {lw}/{ll} ما تنفذ {lnf} | أعلى صعود متوسط {g.up.mean():.0f}% وسيط {g.up.median():.0f}% | أقل نزول متوسط {g.dn.mean():.0f}% | إغلاق {g.cl.mean():+.1f}%"
print("=== حسب النوع ===")
for k, g in df.groupby("kind"): print(k, summ(g))
print("\n=== حسب النوع × الجلسة ===")
for (k, s), g in df.groupby(["kind", "ses"]): print(k, s, summ(g))
print("\n=== حسب اليوم ===")
for k, g in df.groupby("day"): print(k, summ(g))
print("\n=== أفضل 12 ===")
print(df.sort_values("up", ascending=False).head(12)[["kind","sym","day","ses","p","up","dn","r5"]].round(1).to_string(index=False))
print("\n=== أسوأ 8 ===")
print(df.sort_values("dn").head(8)[["kind","sym","day","ses","p","up","dn","r5"]].round(1).to_string(index=False))
df.round(2).to_csv("week_eval.csv", index=False)
print("\nCSV_START"); print(df.round(2).to_csv(index=False)); print("CSV_END")
