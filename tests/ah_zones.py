"""🔻 الأسهم اللي طارت من الأفتر: منطقة الطلب الحين وهل نازلة لها — رسالة وحدة على ntfy"""
import json, sys, urllib.request, yfinance as yf, pandas as pd
from datetime import datetime, timezone, timedelta
fp = lambda x: f"{x:.4f}" if x < 1 else f"{x:.2f}"
rows = []
for sym in [a for a in sys.argv[1:] if not a.startswith("--")]:
    try:
        d = yf.Ticker(sym).history(period="5d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
        d.index = d.index.tz_convert("America/New_York")
    except Exception as e:
        print(sym, "fail", e); continue
    days = sorted(set(d.index.date))
    if len(days) < 2: continue
    prev = days[-2]
    reg = d[(d.index.date == prev) & (d.index.time < pd.Timestamp("16:00").time())]
    if reg.empty: continue
    pc = float(reg["Close"].iloc[-1])
    after = d[d.index > reg.index[-1]]
    if after.empty: continue
    ih = after["High"].values.argmax(); hi = float(after["High"].iloc[ih])
    base = min(pc, float(after["Low"].iloc[:ih + 1].min()))
    px = float(after["Close"].iloc[-1]); run = hi - base
    if run <= 0 or hi < base * 1.08: continue
    e = hi - 0.382 * run; ch = max(hi - 0.5 * run, e * 0.96); st = max((hi - 0.618 * run) * 0.995, e * 0.93)
    t1, t2, t3 = hi - 0.236 * run, hi, hi + 0.272 * run
    tlo = float(after["Low"].iloc[ih:].min())
    last15 = after.iloc[-15:]
    falling = float(last15["Close"].iloc[-1]) < float(last15["Close"].iloc[0])
    if tlo <= st: s, o = "❌ كسر الوقف بعد القمة — تجنبه", 5
    elif px >= ch * 0.99 and px <= e * 1.01: s, o = "📍 داخل منطقة الطلب الحين", 0
    elif px > e and px <= e * 1.12: s, o = ("🔻 نازل لمنطقة الطلب — قريب" if falling else "⏳ قريب من المنطقة"), 1
    elif px > e: s, o = ("🔻 نازل — بعيد شوي عن المنطقة" if falling else "⏳ فوق المنطقة — انتظر الترجيع"), 2
    elif tlo <= e: s, o = "✅ لمس المنطقة وارتد" if px > e else "⚠️ تحت المنطقة وفوق الوقف", 3
    else: s, o = "⚠️ تحت المنطقة وفوق الوقف", 4
    rows.append((o, sym, f"{s}\n🚀 طار {fp(base)} ← {fp(hi)} (+{(hi/base-1)*100:.0f}%) | الحين {fp(px)}\n📍 طرف الذيل المتوقع: {fp(ch)} – {fp(e)}\n🛒 ادخل {fp(e)} | أرخص {fp(ch)}\n🛑 وقف {fp(st)}\n🎯 {fp(t1)} | {fp(t2)} | {fp(t3)}"))
rows.sort()
if "--nosend" in sys.argv:
    for o, sym, txt in rows: print("AZ", o, sym, txt.replace("\n", " ¦ "))
    sys.exit(0)
if "--each" in sys.argv or True:
    for o, sym, txt in rows:
        if o >= 5: continue
        tv = f"https://www.tradingview.com/chart/?symbol={sym}&interval=15"
        body = {"topic": "YOUNES17", "title": f"🔻 {sym} — منطقة الطلب", "message": txt, "priority": 4, "tags": [], "click": tv,
                "actions": [{"action": "view", "label": "تردينق فيو", "url": tv},
                            {"action": "view", "label": "عوائد", "url": "shortcuts://run-shortcut?name=%D8%B9%D9%88%D8%A7%D8%A6%D8%AF"},
                            {"action": "view", "label": "دراية", "url": "derayah://"}]}
        urllib.request.urlopen(urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=20)
    print("sent each"); sys.exit(0)
msg = "\n\n".join(r[2] for r in rows) + f"\n\n🕒 {datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M')} الرياض"
print(msg)
req = urllib.request.Request("https://ntfy.sh", data=json.dumps({"topic": "YOUNES17", "title": "🔻 طارت من الأفتر — وين منطقة الطلب",
      "message": msg, "priority": 4, "tags": []}).encode(), headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).status)
