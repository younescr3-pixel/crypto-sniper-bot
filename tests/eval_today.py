"""إحصائية اليوم على أوامر كل تنبيه الحقيقية — بيع ثلث عند كل هدف، الوقف للدخول بعد الهدف 1، 267$ للصفقة"""
import json, yfinance as yf, pandas as pd
A = json.load(open("tests/today_alerts.json"))
syms = sorted({a["sym"] for a in A}); data = {}
for k in range(0, len(syms), 50):
    dl = yf.download(syms[k:k+50], period="1d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    for s in syms[k:k+50]:
        try: data[s] = dl[s].dropna(subset=["Close"])
        except Exception: pass
B = 267.0; rows = []
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty: continue
    t0 = pd.Timestamp(a["ts"]); fut = d[d.index > t0]
    if len(fut) < 3: continue
    et = t0.tz_convert("America/New_York"); m = et.hour * 60 + et.minute
    ses = "بريماركت" if m < 570 else ("السوق" if m < 960 else "أفتر")
    e, stop, tg = a["entry"], a["stop"], a["tg"]
    fill_t = None; hit = 0; sold = 0; pnl = 0; cur = stop; res = None; minlow = float(fut["Low"].min())
    for t, r in fut.iterrows():
        if fill_t is None:
            if a["market"] or r["Low"] <= e:
                fill_t = t; px = e if not a["market"] else e
                if r["Low"] <= cur and not a["market"]: res = "وقف"; pnl = cur / px - 1; break
            elif r["High"] >= tg[1]: res = "طار بدون ما ينفذ"; break
            continue
        if r["Low"] <= cur:
            pnl += (1 - sold) * (cur / px - 1); res = "وقف" if hit == 0 else f"هدف{hit} ثم تعادل"; break
        while hit < 3 and r["High"] >= tg[hit]:
            pnl += (1 / 3) * (tg[hit] / px - 1); sold += 1 / 3; hit += 1; cur = max(cur, px)
        if hit == 3: res = "الأهداف الثلاثة"; break
    if res is None:
        if fill_t is None: res = "ما تنفذ"
        else: pnl += (1 - sold) * (float(fut["Close"].iloc[-1]) / px - 1); res = f"مفتوح بعد هدف{hit}" if hit else "مفتوح"
    filled = fill_t is not None
    fm = (fill_t.tz_convert("America/New_York").hour * 60 + fill_t.tz_convert("America/New_York").minute) if filled else 0
    fee = 0 if (not filled or 570 <= fm < 960) else 4.57
    rows.append(dict(kind=a["kind"], sym=a["sym"], ses=ses, t=str(et)[11:16], entry=e, fill=filled, res=res, pnl=pnl * 100,
                     usd=B * pnl - fee, miss=(minlow / e - 1) * 100))
df = pd.DataFrame(rows); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print("=== حسب النوع ===")
for k, g in df.groupby("kind"):
    f = g[g.fill]; w = f.res.str.contains("هدف").sum(); s = (f.res == "وقف").sum()
    print(f"{k}: تنبيهات {len(g)} | تنفذ {len(f)} | هدف1+ {w} | وقف {s} | نجاح {w / max(w + s, 1) * 100:.0f}% | متوسط {f.pnl.mean() if len(f) else 0:+.1f}% | الصافي ${g.usd.sum():+.0f}")
    print("    ", dict(g.res.value_counts()))
print("\n=== × الجلسة ===")
for (k, s_), g in df.groupby(["kind", "ses"]):
    f = g[g.fill]; w = f.res.str.contains("هدف").sum(); s = (f.res == "وقف").sum()
    print(f"{k} {s_}: n={len(g)} تنفذ {len(f)} هدف1+ {w} وقف {s} الصافي ${g.usd.sum():+.0f}")
print(f"\nالمجموع الصافي ${df.usd.sum():+.0f} | تنفذ {df.fill.sum()} من {len(df)}")
nf = df[~df.fill]
if len(nf): print(f"اللي ما تنفذت: وسيط أقرب مسافة للأمر {nf.miss.median():+.1f}%")
print(df.sort_values("usd", ascending=False).round(1).to_string(index=False))
