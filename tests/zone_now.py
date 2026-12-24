"""📍 طرف الذيل المتوقع لأسهم معيّنة الحين، ويرسلها على ntfy — python tests/zone_now.py SYM1 SYM2"""
import json, sys, urllib.request, yfinance as yf
from datetime import datetime, timezone, timedelta
fp = lambda x: f"{x:.4f}" if x < 1 else f"{x:.2f}"
for sym in sys.argv[1:]:
    try:
        t = yf.Ticker(sym)
        d = t.history(period="2d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
        dd = t.history(period="5d", interval="1d", auto_adjust=False)
        day = d.index[-1].date(); tdy = d[d.index.date == day]
        pc = float(dd["Close"].iloc[-2]) if dd.index[-1].date() == day else float(dd["Close"].iloc[-1])
    except Exception as e:
        print(sym, "fail", e); continue
    px = float(tdy["Close"].iloc[-1]); hi = float(tdy["High"].max()); ih = tdy["High"].values.argmax()
    base = min(float(tdy["Low"].iloc[:ih + 1].min()), pc)
    run = hi - base
    if run <= 0 or hi < base * 1.08:
        msg = f"السعر {fp(px)} | إغلاق أمس {fp(pc)} | قمة اليوم {fp(hi)}\nما فيه طلعة واضحة اليوم (أقل من 8%) — ما فيه طرف ذيل"
    else:
        e = hi - 0.382 * run; l50 = hi - 0.5 * run; ch = max(l50, e * 0.96)
        st = max((hi - 0.618 * run) * 0.995, e * 0.93)
        t1, t2, t3 = hi - 0.236 * run, hi, hi + 0.272 * run
        tlo = float(tdy["Low"].iloc[ih:].min())
        if tlo <= st: s = "❌ نزل تحت الوقف بعد القمة"
        elif px > e * 1.03: s = "⏳ فوق المنطقة — حط أمرك وانتظر الترجيع"
        elif px >= ch * 0.99: s = "📍 داخل المنطقة الحين"
        else: s = "⚠️ تحت المنطقة وفوق الوقف"
        msg = (f"🚀 طار من {fp(base)} لين {fp(hi)} ({(hi / base - 1) * 100:+.0f}%) | الحين {fp(px)}\n"
               f"📍 طرف الذيل المتوقع: {fp(ch)} – {fp(e)}\n{s}\n"
               f"🛒 ادخل {fp(e)} | أرخص {fp(ch)}\n🛑 وقف {fp(st)} ({(st / e - 1) * 100:.0f}%)\n🎯 {fp(t1)} | {fp(t2)} | {fp(t3)}")
    msg += f"\n🕒 {datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M')} الرياض"
    print(sym, "\n" + msg + "\n")
    req = urllib.request.Request("https://ntfy.sh", data=json.dumps({"topic": "YOUNES17", "title": f"📍 {sym} — طرف الذيل المتوقع",
          "message": msg, "priority": 4, "tags": [], "click": f"https://www.tradingview.com/chart/?symbol={sym}&interval=15"}).encode(),
          headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20)
