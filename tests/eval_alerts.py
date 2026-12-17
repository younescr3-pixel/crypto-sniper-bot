"""تقييم أنواع تنبيهات النزول: من سعر التنبيه لين نهاية اليوم"""
import json, yfinance as yf, pandas as pd
from collections import defaultdict
A = json.load(open("tests/alerts_eval.json"))
syms = sorted({a["sym"] for a in A})
data = {}
for k in range(0, len(syms), 50):
    ch = syms[k:k+50]
    dl = yf.download(ch, start="2026-12-14", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    for s in ch:
        try: data[s] = dl[s].dropna(subset=["Close"])
        except Exception: pass
def ev(d, t0, entry):
    """+5% قبل -5% ؟ وأعلى صعود وأقل نزول"""
    res = None
    for _, r in d.iterrows():
        if r["Low"] <= entry * 0.95 and res is None: res = "L"
        if r["High"] >= entry * 1.05 and res is None: res = "W"
        if res: break
    return res or "-", (d["High"].max()/entry-1)*100, (d["Low"].min()/entry-1)*100, (d["Close"].iloc[-1]/entry-1)*100
out = defaultdict(list); rows = []
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty: continue
    t0 = pd.Timestamp(a["ts"])
    et = d.index.tz_convert("America/New_York")
    day = d[(et.date == t0.tz_convert("America/New_York").date()) & (d.index > t0)]
    if len(day) < 5: continue
    p = a["p"]
    res, up, dn, cl = ev(day, t0, p)
    # أمر محدد 3% تحت سعر التنبيه
    lim = p * 0.97; hit = day[day["Low"] <= lim]
    if len(hit):
        r2 = ev(day[day.index >= hit.index[0]].iloc[1:], hit.index[0], lim)[0] if len(day[day.index > hit.index[0]]) else "-"
    else: r2 = "لم ينفذ"
    rows.append(dict(kind=a["kind"], sym=a["sym"], day=a["ts"][5:10], p=p, res=res, up=round(up,1), dn=round(dn,1), close=round(cl,1), lim3=r2))
df = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(df.sort_values(["kind","day"]).to_string(index=False))
print("\n=== ملخص ===")
for k, g in df.groupby("kind"):
    w=(g.res=="W").sum(); l=(g.res=="L").sum()
    lw=(g.lim3=="W").sum(); ll=(g.lim3=="L").sum(); ln=(g.lim3=="لم ينفذ").sum()
    print(f"{k}: n={len(g)} | من سعر التنبيه: ربح5%={w} خسارة5%={l} | متوسط أعلى صعود {g.up.mean():.1f}% | متوسط أقل نزول {g.dn.mean():.1f}% | الإغلاق {g.close.mean():+.1f}% | ليمت -3%: ربح={lw} خسارة={ll} ما تنفذ={ln}")
