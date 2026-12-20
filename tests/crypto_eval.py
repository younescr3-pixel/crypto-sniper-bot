"""إحصائية تجربة الكريبتو: كل تنبيه على أوامره الحقيقية — بيع ثلث عند كل هدف، والوقف يرتفع للدخول بعد الهدف 1"""
import json, urllib.request, datetime as dt, time
A = json.load(open("tests/crypto_alerts.json"))
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read())
def candles_since(sym, t0ms):
    rows = []; after = ""
    for _ in range(12):
        d = get(f"https://www.okx.com/api/v5/market/candles?instId={sym}-USDT&bar=1m&limit=300{after}")["data"]
        if not d: break
        rows += d; oldest = int(d[-1][0])
        if oldest <= t0ms: break
        after = f"&after={oldest}"; time.sleep(0.1)
    rows = sorted({int(r[0]): (int(r[0]), float(r[2]), float(r[3]), float(r[4])) for r in rows}.values())
    return [r for r in rows if r[0] >= t0ms]
res = []
for a in A:
    t0 = int(dt.datetime.fromisoformat(a["t"]).timestamp() * 1000)
    fut = candles_since(a["sym"], t0)
    orders, stop, tg = a["orders"], a["stop"], a["tg"]
    if a["kind"] == "✅": orders = [a["p"]]
    filled = []; sold = 0.0; pnl = 0.0; cur = stop; hit = 0; out = None; low = min(r[2] for r in fut) if fut else None
    for ts, h, l, c in fut:
        for px in orders:
            if px not in filled and l <= px: filled.append(px)
        if not filled: 
            if h >= tg[1] and not filled: out = "طار بدون ما ينفذ"; break
            continue
        avg = sum(filled) / len(filled); w = len(filled) / len(orders)
        if l <= cur:
            pnl += (1 - sold) * (cur / avg - 1) * w; out = "وقف" if hit == 0 else f"هدف{hit} ثم تعادل"; break
        while hit < 3 and h >= tg[hit]:
            pnl += (1 / 3) * (tg[hit] / avg - 1) * w; sold += 1 / 3; hit += 1; cur = max(cur, avg)
        if hit == 3: out = "الأهداف الثلاثة"; break
    if out is None:
        if not filled: out = "ما تنفذ"
        else:
            avg = sum(filled) / len(filled); w = len(filled) / len(orders)
            pnl += (1 - sold) * (fut[-1][3] / avg - 1) * w; out = f"مفتوح (هدف{hit})" if hit else "مفتوح"
    # وين وصل الذيل: أقل سعر بعد التنبيه قبل ما يوصل الهدف 1
    lo = None
    for ts, h, l, c in fut:
        lo = l if lo is None else min(lo, l)
        if h >= tg[0] and lo < a["p"]: break
    res.append((a["t"][11:16], a["kind"], a["sym"], a["p"], len(filled), out, pnl * 100, (lo / a["p"] - 1) * 100 if lo else 0, lo, orders))
print(f"{'الوقت':6} {'نوع':3} {'العملة':7} {'تنفذ':4} {'النتيجة':22} {'ربح%':>6} {'أقل نزول%':>9}")
for r in res:
    print(f"{r[0]:6} {r[1]:3} {r[2]:7} {r[4]}/{len(r[9])}  {r[5]:22} {r[6]:+6.2f} {r[7]:+8.1f}  orders={['%.5g' % x for x in r[9]]} low={r[8]:.5g}")
for k in ("🔻", "✅"):
    g = [r for r in res if r[1] == k]; f = [r for r in g if r[4] > 0]
    st = sum(1 for r in f if r[5] == "وقف"); win = sum(1 for r in f if "هدف" in r[5] or "الأهداف" in r[5])
    print(f"\n{k}: تنبيهات {len(g)} | تنفذ {len(f)} | وصل هدف1+ {win} | وقف {st} | مجموع {sum(r[6] for r in g):+.1f}% | متوسط المنفذ {sum(r[6] for r in f)/max(len(f),1):+.2f}%")
    for o in sorted({r[5] for r in g}): print("   ", o, sum(1 for r in g if r[5] == o))
