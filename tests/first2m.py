"""تجربة: أول شمعة دقيقتين خضرا مقفلة من دعم، بعد إغلاق السوق (16:00-20:00 نيويورك). ما ترسل أي تنبيه."""
import os, json, time, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import statistics as S
NY = ZoneInfo("America/New_York")
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}

def get(u):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:
            err = e; time.sleep(3 * (k + 1))
    print("ERR", err); return {}

def bars(syms, a, b, tf):
    out, tok = defaultdict(list), None
    f = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    while True:
        q = dict(symbols=",".join(syms), timeframe=tf, start=f(a), end=f(b), feed="sip", limit=10000)
        if tok: q["page_token"] = tok
        j = get("https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(q))
        for s, l in (j.get("bars") or {}).items():
            out[s] += [(datetime.fromisoformat(x["t"].replace("Z", "+00:00")), x["o"], x["h"], x["l"], x["c"], x["v"]) for x in l]
        tok = j.get("next_page_token")
        if not tok: return out

def two(b):
    g = {}
    for t, o, h, l, c, v in b:
        k = t.replace(minute=t.minute - t.minute % 2, second=0)
        if k in g:
            x = g[k]; g[k] = (k, x[1], max(x[2], h), min(x[3], l), c, x[5] + v)
        else: g[k] = (k, o, h, l, c, v)
    return [g[k] for k in sorted(g)]


def first2m(x, j, sup, thr, act):
    """أول شمعة دقيقتين مرتفعة من الدعم (x = شموع مقفلة: وقت، افتتاح، أعلى، أدنى، إغلاق)"""
    if j < 4:
        return None
    t, o, h, l, c = x[j][:5]; pc = x[j-1][4]; st = min(o, pc)
    if st <= 0 or c <= o or c <= pc or (c / st - 1) * 100 < thr:
        return None
    if sum(1 for z in x[max(0, j-10):j] if (t - z[0]).total_seconds() <= 1200) < act:
        return None                                   # سهم شبه ميت
    base = min(l, x[j-1][3], x[j-2][3])
    if max(z[4] for z in x[j-4:j]) > base * 1.03 or x[j-1][4] > x[j-1][1] * 1.01:
        return None                                   # مو الأولى: بدأ يطلع قبلها
    near = [(w, n) for w, n in sup if w > 0 and 0.98 * w <= base <= 1.02 * w and c > w]
    return ((c / st - 1) * 100, near[0][0], near[0][1], base) if near else None

def main():
    import yfinance as yf
    from yfinance import EquityQuery as Q
    syms = []
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.8, 14]), Q("gt", ["avgdailyvol3m", 5000])])
    for off in range(0, 5000, 250):
        r = yf.screen(q, offset=off, size=250, sortField="avgdailyvol3m", sortAsc=False).get("quotes", [])
        syms += [x["symbol"] for x in r if x["symbol"].isalpha()]
        if len(r) < 250: break
    syms = sorted(set(syms)); print("stocks", len(syms))
    now = datetime.now(timezone.utc) - timedelta(minutes=16)
    daily = {}
    for i in range(0, len(syms), 200):
        daily.update(bars(syms[i:i+200], now - timedelta(days=45), now, "1Day"))
    days = sorted({b[0].astimezone(NY).date() for l in daily.values() for b in l})
    today = datetime.now(NY).date()
    days = [d for d in days if d < today][-20:]
    print("days", *days)
    sig = []; T = (1, 2, 3, 5); A = (0, 4, 7)
    for d in days:
        a = datetime(d.year, d.month, d.day, 15, 30, tzinfo=NY); cl = a.replace(hour=16, minute=0); e = a.replace(hour=20)
        ok = {}
        for s, l in daily.items():
            i = next((i for i, b in enumerate(l) if b[0].astimezone(NY).date() == d), None)
            if i and 1.2 <= l[i][4] <= 10: ok[s] = (l[i-1], l[i])
        ks = sorted(ok)
        for i in range(0, len(ks), 100):
            for s, bb in bars(ks[i:i+100], a, e, "1Min").items():
                x = two(bb); pv, td = ok[s]
                sup = [(td[4], "close"), (td[3], "daylow"), (pv[3], "prevlow"), (pv[4], "prevclose")]
                for thr in T:
                    for act in A:
                        for j in range(4, len(x)):
                            if x[j][0] < cl: continue
                            r = first2m(x, j, sup, thr, act)
                            if not r: continue
                            fut = x[j+1:]
                            if not fut: sig.append((d, thr, act, None, None, None)); break
                            def sim(en, f):
                                stop = max(min(r[3] * 0.99, en * 0.99), en * 0.93)
                                for z in f:
                                    if z[3] <= stop: return (stop / en - 1) * 100
                                    if z[2] >= en * 1.05: return 5.0
                                return (f[-1][4] / en - 1) * 100
                            mid = (min(x[j][1], x[j-1][4]) + x[j][4]) / 2
                            q = next((q for q, z in enumerate(fut) if z[3] <= mid), None)
                            sig.append((d, thr, act, (max(z[2] for z in fut) / fut[0][1] - 1) * 100, sim(fut[0][1], fut), sim(mid, fut[q:]) if q is not None else None))
                            break
    print("RES thr act | night(min-max) | hit5 | win avg | halves avg | mid: fill avg")
    for thr in T:
        for act in A:
            r = [z for z in sig if z[1] == thr and z[2] == act]; f = [z for z in r if z[4] is not None]
            if not f: continue
            n = [sum(z[0] == d for z in r) for d in days]; m = [z[4] for z in f]; g = [z[5] for z in f if z[5] is not None]
            h = [S.mean([z[4] for z in f if z[0] in p] or [0]) for p in (days[:len(days)//2], days[len(days)//2:])]
            print(f"RES {thr} {act} | {len(r)/len(days):.1f} ({min(n)}-{max(n)}) | {100*sum(z[3]>=5 for z in f)/len(f):.0f}% | {100*sum(k>0 for k in m)/len(m):.0f}% {S.mean(m):+.2f} | {h[0]:+.2f} {h[1]:+.2f} | {100*len(g)/len(f):.0f}% {S.mean(g) if g else 0:+.2f} | n={len(f)}")
if __name__ == "__main__":
    main()
