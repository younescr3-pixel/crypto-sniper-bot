"""👀 تحديث قائمة المراقبة: السعر الحين مقابل منطقة طرف الذيل، ويرسلها على ntfy"""
import json, urllib.request, yfinance as yf
from datetime import datetime, timezone, timedelta
W = [  # sym, lo, hi(entry), stop, t1, t2, t3, src
 ("FLD", .2813, .2928, .2723, .3069, .3297, .3560, "⏰"), ("JDZG", 1.28, 1.32, 1.24, 1.37, 1.44, 1.52, "🌆"),
 ("XRX", 1.36, 1.39, 1.33, 1.42, 1.48, 1.55, "🌆"), ("ZBAO", 3.80, 3.95, 3.67, 4.13, 4.42, 4.75, "🌆"),
 ("BTCT", .6092, .6328, .5885, .6619, .7090, .7633, "🌆"), ("VRAX", .4582, .4773, .4439, .5010, .5394, .5836, "🌆"),
 ("HSCS", 1.39, 1.42, 1.37, 1.44, 1.49, 1.54, "⏰"), ("MDXG", 3.17, 3.22, 3.09, 3.29, 3.41, 3.54, "🌆")]
fp = lambda x: f"{x:.4f}" if x < 1 else f"{x:.2f}"
L = []; rank = []
for sym, lo, hi, st, t1, t2, t3, src in W:
    try:
        d = yf.Ticker(sym).history(period="1d", interval="1m", prepost=True, auto_adjust=False).dropna(subset=["Close"])
        px = float(d["Close"].iloc[-1]); dlo = float(d["Low"].min()); dhi = float(d["High"].max())
    except Exception:
        continue
    if dlo <= st: s = "❌ ضرب الوقف اليوم"; o = 4
    elif px > hi * 1.03: s = "⏳ فوق المنطقة — انتظر الترجيع"; o = 2
    elif px >= lo * 0.99: s = "📍 داخل المنطقة الحين"; o = 0
    elif px > st: s = "⚠️ تحت المنطقة وفوق الوقف"; o = 3
    else: s = "❌ تحت الوقف"; o = 4
    if dlo <= hi and dlo > st and px > hi * 1.03: s = "✅ لمس المنطقة وارتد"; o = 1
    rank.append((o, sym, f"{src} {sym} الحين {fp(px)} (اليوم {fp(dlo)}–{fp(dhi)})\n   {s}\n   🛒 {fp(hi)} | 🛑 {fp(st)} | 🎯 {fp(t1)} | {fp(t2)} | {fp(t3)}"))
rank.sort()
msg = "\n\n".join(x[2] for x in rank) + f"\n\n🕒 {datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M')} الرياض — بريماركت"
print(msg)
req = urllib.request.Request("https://ntfy.sh", data=json.dumps({"topic": "YOUNES17", "title": "👀 تحديث المراقبة — وين وصلت الحين",
      "message": msg, "priority": 4, "tags": []}).encode(), headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).status)
