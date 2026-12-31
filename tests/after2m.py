"""تجربة: شمعة دقيقتين خضرا مقفلة من دعم، بعد إغلاق السوق (16:00-20:00 نيويورك). ما ترسل أي تنبيه."""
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

EX = []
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
        daily.update(bars(syms[i:i+200], now - timedelta(days=25), now, "1Day"))
    days = sorted({b[0].astimezone(NY).date() for l in daily.values() for b in l})
    today = datetime.now(NY).date()
    days = [d for d in days if d < today][-10:]
    print("days", *days)
    sig = []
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
                done = set()
                for j in range(1, len(x)):
                    t, o, h, l, c, v = x[j]
                    if t < cl: continue
                    pc = x[j-1][4]
                    base = min(l, x[j-1][3]); st = min(o, pc)
                    if c <= o or c <= pc: continue
                    near = [w for w, n in sup if 0.98 * w <= base <= 1.02 * w and c > w]
                    if not near: continue
                    up = (c / st - 1) * 100; dol = v * c
                    fut = [z for z in x[j+1:]]
                    for thr in (0.01, 1, 2, 3, 5):
                        for md in (0, 5000, 25000):
                            if up >= thr and dol >= md and (thr, md) not in done:
                                done.add((thr, md))
                                if not fut: sig.append((d, s, thr, md, t, up, None, None)); continue
                                en = fut[0][1]; stop = min(base * 0.99, en * 0.99); stop = max(stop, en * 0.93); tg = en * 1.05; res = None
                                for z in fut:
                                    if z[3] <= stop: res = stop / en - 1; break
                                    if z[2] >= tg: res = 0.05; break
                                if res is None: res = fut[-1][4] / en - 1
                                if thr == 3 and md == 25000: EX.append((d, s, t, up, near[0], [n for w, n in sup if w == near[0]][0], en, stop, tg, res, x[max(0, j-12):j+19], j - max(0, j-12)))
                                sig.append((d, s, thr, md, t, up, (max(z[2] for z in fut) / en - 1) * 100, res * 100))
        print(d, "scanned", len(ks), flush=True)
    print("\nthr% min$ | alerts/night(min-max) | hit+5% | hit+10% | win | avg | median | n")
    for thr in (0.01, 1, 2, 3, 5):
        for md in (0, 5000, 25000):
            r = [z for z in sig if z[2] == thr and z[3] == md]
            if not r: continue
            n = [sum(z[0] == d for z in r) for d in days]; f = [z for z in r if z[6] is not None]
            m = [z[7] for z in f]
            print(f"{thr:>4} {md:>6} | {len(r)/len(days):.1f} ({min(n)}-{max(n)}) | {100*sum(z[6]>=5 for z in f)/len(f):.0f}% | {100*sum(z[6]>=10 for z in f)/len(f):.0f}% | {100*sum(k>0 for k in m)/len(m):.0f}% | {S.mean(m):+.2f} | {S.median(m):+.2f} | n={len(f)}")
main()
for d, s, t, up, w, n, en, st, tg, res, b, k in EX:
    if len(b) >= 25 and k >= 8:
        print("EX", json.dumps(dict(d=str(d), s=s, t=t.astimezone(NY).strftime("%H:%M"), up=round(up, 2), sup=w, kind=n, en=en, st=round(st, 4), tg=round(tg, 4), res=round(res*100, 2), k=k, b=[[z[0].astimezone(NY).strftime("%H:%M"), *z[1:5]] for z in b])))
