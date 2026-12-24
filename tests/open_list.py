"""🔔 افتتاح السوق: الأسهم اللي طارت اليوم ووين منطقة الطلب حقتها — رسالة لكل سهم (ألباكا)"""
import os, sys, json, urllib.request
from datetime import datetime, timezone, timedelta
H = {"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")}
get = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30).read())
fp = lambda x: f"{x:.4f}" if x < 1 else f"{x:.2f}"
today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
m = get("https://data.alpaca.markets/v1beta1/screener/stocks/movers?top=50")
cands = [g["symbol"] for g in m.get("gainers", []) if 0.7 <= float(g.get("price") or 0) <= 5 and g["symbol"].isalpha()]
a = get("https://data.alpaca.markets/v1beta1/screener/stocks/most-actives?by=volume&top=100")
cands += [g["symbol"] for g in a.get("most_actives", []) if g["symbol"].isalpha()]
cands += [s for s in sys.argv[1:] if s.isalpha()]
cands = sorted(set(cands))
print("OL cands", len(cands))
def bars(syms, tf, start, feed="sip"):
    B = {}; tok = None
    u = f"https://data.alpaca.markets/v2/stocks/bars?symbols={','.join(syms)}&timeframe={tf}&start={start}&limit=10000&feed={feed}&adjustment=raw"
    while True:
        d = get(u + (f"&page_token={tok}" if tok else ""))
        for s, bs in d.get("bars", {}).items(): B.setdefault(s, []).extend(bs)
        tok = d.get("next_page_token")
        if not tok: return B
rows = []
for k in range(0, len(cands), 100):
    ch = cands[k:k + 100]
    D = bars(ch, "1Day", (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d"))
    M = bars(ch, "1Min", f"{today}T09:00:00Z")
    try:
        lt = get(f"https://data.alpaca.markets/v2/stocks/trades/latest?symbols={','.join(ch)}&feed=iex").get("trades", {})
    except Exception:
        lt = {}
    for s in ch:
        dd = [b for b in D.get(s, []) if not b["t"].startswith(today)]
        bs = M.get(s, [])
        if not dd or len(bs) < 5: continue
        pc = dd[-1]["c"]
        ih = max(range(len(bs)), key=lambda i: bs[i]["h"]); hi = bs[ih]["h"]
        base = min(pc, min(b["l"] for b in bs[:ih + 1]))
        px = (lt.get(s) or {}).get("p") or bs[-1]["c"]
        if not (0.7 <= px <= 5) or hi < base * 1.15: continue
        run = hi - base
        e = hi - 0.382 * run; chp = max(hi - 0.5 * run, e * 0.96); st = max((hi - 0.618 * run) * 0.995, e * 0.93)
        t1, t2, t3 = hi - 0.236 * run, hi, hi + 0.272 * run
        tlo = min(b["l"] for b in bs[ih:])
        dol = sum(b["v"] * b.get("vw", b["c"]) for b in bs)
        if dol < 300_000: continue
        if tlo <= st: continue                         # كسر الوقف بعد القمة — نتجاهله
        if px <= e * 1.01: s_, o = "📍 داخل منطقة الطلب الحين", 0
        elif px <= e * 1.10: s_, o = "🔻 قريب من منطقة الطلب", 1
        else: s_, o = "⏳ فوق المنطقة — حط أمرك وانتظره يرجع", 2
        rows.append((o, -(hi / base), s, f"{s_}\n🚀 طار {fp(base)} ← {fp(hi)} (+{(hi/base-1)*100:.0f}%) | الحين {fp(px)}\n📍 طرف الذيل المتوقع: {fp(chp)} – {fp(e)}\n🛒 ادخل {fp(e)} | أرخص {fp(chp)}\n🛑 وقف {fp(st)}\n🎯 {fp(t1)} | {fp(t2)} | {fp(t3)}\n💧 سيولة اليوم {dol/1e6:.1f} مليون$"))
rows.sort()
for o, _, s, txt in rows[:7]:
    print("OL", s, txt.replace("\n", " ¦ "))
    if "--nosend" in sys.argv: continue
    tv = f"https://www.tradingview.com/chart/?symbol={s}&interval=15"
    body = {"topic": "YOUNES17", "title": f"🔔 {s} — طار اليوم | منطقة الطلب", "message": txt, "priority": 4, "tags": [], "click": tv,
            "actions": [{"action": "view", "label": "تردينق فيو", "url": tv},
                        {"action": "view", "label": "عوائد", "url": "shortcuts://run-shortcut?name=%D8%B9%D9%88%D8%A7%D8%A6%D8%AF"},
                        {"action": "view", "label": "دراية", "url": "derayah://"}]}
    urllib.request.urlopen(urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=20)
print("OL done", len(rows))
