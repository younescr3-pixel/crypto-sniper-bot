"""نفس التنبيهات بتعديلات: وقف أقرب / بيع نص عند الهدف 1"""
import json, urllib.request, datetime as dt, time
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
data = {i: candles_since(a["sym"], int(dt.datetime.fromisoformat(a["t"]).timestamp() * 1000)) for i, a in enumerate(A)}
def run(a, fut, stop, part1, be):
    orders = [a["p"]] if a["kind"] == "✅" else a["orders"]; tg = a["tg"]
    parts = [part1, (1 - part1) / 2, (1 - part1) / 2]
    filled = []; sold = 0; pnl = 0; cur = stop; hit = 0
    for ts, h, l, c in fut:
        for px in orders:
            if px not in filled and l <= px: filled.append(px)
        if not filled: continue
        avg = sum(filled) / len(filled); w = len(filled) / len(orders)
        if l <= cur: return pnl + (1 - sold) * (cur / avg - 1) * w, "S" if hit == 0 else "B"
        while hit < 3 and h >= tg[hit]:
            pnl += parts[hit] * (tg[hit] / avg - 1) * w; sold += parts[hit]; hit += 1
            if be: cur = max(cur, avg)
        if hit == 3: return pnl, "T3"
    if not filled: return 0, "NF"
    avg = sum(filled) / len(filled); w = len(filled) / len(orders)
    return pnl + (1 - sold) * (fut[-1][3] / avg - 1) * w, "O"
for name, tight, part1, be in [("الحالي", False, 1/3, True), ("وقف أقرب", True, 1/3, True), ("وقف أقرب + نص عند هدف1", True, .5, True), ("وقف أقرب + بدون رفع الوقف", True, 1/3, False)]:
    tot = {"🔻": 0, "✅": 0}; st = {"🔻": 0, "✅": 0}
    for i, a in enumerate(A):
        if a["kind"] == "🔻":
            z38, z50 = a["orders"]; rng = (z38 - z50) / .118; hi = z38 + .382 * rng; z618 = hi - .618 * rng
            stop = z618 * .995 if tight else a["stop"]
        else:
            stop = max(a["stop"], a["p"] * .975) if tight else a["stop"]
        p, r = run(a, data[i], stop, part1, be); tot[a["kind"]] += p * 100; st[a["kind"]] += r == "S"
    print(f"{name:28s} 🔻 مجموع {tot['🔻']:+6.1f}% (وقف {st['🔻']}) | ✅ مجموع {tot['✅']:+6.1f}% (وقف {st['✅']})")
