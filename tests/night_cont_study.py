"""دراسة: الأسهم اللي ارتفعت 10%+ في الأفتر/الليل — كم استمر اليوم الثاني؟ (قراءة بس، بدون إرسال)"""
import os, time, json, gzip, base64, urllib.parse, urllib.request, urllib.error, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
H = {"APCA-API-KEY-ID": os.getenv("ALPACA_KEY"), "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET")}
D = "https://data.alpaca.markets"
T0 = time.time(); START = "2026-06-15"
lk = threading.Lock(); nxt = [0.0]
def api(u, p):
    for k in range(8):
        with lk:
            w = max(0, nxt[0] - time.time()); nxt[0] = max(time.time(), nxt[0]) + 0.33
        time.sleep(w)
        try:
            with urllib.request.urlopen(urllib.request.Request(u + "?" + urllib.parse.urlencode(p), headers=H), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 and k > 1: print("SX ERR", e.code, e.read()[:150]); return {}
            time.sleep(3)
        except Exception: time.sleep(2)
    return {}
def bars(syms, tf, start, end, feed, adj="raw"):
    p = dict(symbols=",".join(syms), timeframe=tf, start=start, end=end, feed=feed, limit=10000, adjustment=adj); out = {}
    while True:
        j = api(D + "/v2/stocks/bars", p)
        for k, v in (j.get("bars") or {}).items(): out.setdefault(k, []).extend(v)
        if not j.get("next_page_token"): return out
        p["page_token"] = j["next_page_token"]
ny = lambda b: datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
nowz = (datetime.now(timezone.utc) - timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")
a = api("https://paper-api.alpaca.markets/v2/assets", dict(status="active", asset_class="us_equity"))
ONLY = ["AAPL", "CDT", "JWEL", "POAS", "SGLY", "APWC"]
syms = [x["symbol"] for x in a if x["symbol"] in ONLY and x.get("tradable") and x["exchange"] in ("NASDAQ", "NYSE", "AMEX") and x["symbol"].isalpha()
        and not (len(x["symbol"]) == 5 and x["symbol"][-1] in "WRU")]
ch = lambda l, n: [l[i:i + n] for i in range(0, len(l), n)]
raw, spl = {}, {}
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(lambda c: bars(c, "1Day", "2026-05-15", nowz, "sip"), ch(syms, 200)): raw.update(r)
    uni = [s for s, v in raw.items() if any(1 <= b["c"] <= 10 for b in v)]
    for r in ex.map(lambda c: bars(c, "1Day", "2026-05-15", nowz, "sip", "split"), ch(uni, 200)): spl.update(r)
days = sorted({ny(b).date() for b in raw["AAPL"]})
print("SX uni", len(uni), "days", len(days), days[-1], round(time.time() - T0))
AG = {}
def agg(c):
    for feed in ("sip", "boats"):
        for s, bs in bars(c, "30Min", START + "T08:00:00Z", nowz, feed).items():
            for b in bs:
                t = ny(b); m = t.hour * 60 + t.minute; d = t.date()
                if feed == "sip":
                    k = "pm" if 240 <= m < 570 else "rg" if 570 <= m < 960 else "ah" if 960 <= m < 1200 else None
                else:
                    if m >= 1200: d = d; ev = d
                    elif m < 240: ev = d - timedelta(days=1)
                    else: continue
                    q = [x for x in days if x <= ev]
                    if not q: continue
                    d = q[-1]; k = "n1" if m >= 1200 and m < 23 * 60 + 30 else "n2"
                if not k: continue
                r = AG.setdefault((s, d), {}).get(k)
                dv = b["v"] * (b.get("vw") or b["c"])
                if r is None: AG[(s, d)][k] = [b["o"], b["h"], b["l"], b["c"], dv]
                else: r[1] = max(r[1], b["h"]); r[2] = min(r[2], b["l"]); r[3] = b["c"]; r[4] += dv
done = [0]
def job(c):
    if time.time() - T0 > 20 * 60: return
    agg(c); done[0] += 1
with ThreadPoolExecutor(6) as ex: list(ex.map(job, ch(uni, 60)))
print("SX agg", len(AG), "chunks", done[0], "/", len(ch(uni, 60)), round(time.time() - T0))
nx = {d: days[i + 1] for i, d in enumerate(days[:-1])}
E = []
for s in uni:
    R = {ny(b).date(): b for b in raw[s]}; S = {ny(b).date(): b for b in spl.get(s, [])}
    ds = sorted(R); f = {d: S[d]["c"] / R[d]["c"] for d in ds if d in S and R[d]["c"]}
    for i, d in enumerate(ds):
        if str(d) < START or i < 6: continue
        g = AG.get((s, d))
        if not g: continue
        c = R[d]["c"]; ah = g.get("ah"); n1 = g.get("n1")
        al = ah[3] if ah else c
        ahc = (al / c - 1) * 100
        ncg = (n1[3] / al - 1) * 100 if n1 else 0
        A = bool(ah and 10 <= ahc <= 300 and ah[4] >= 50000 and 1 <= al <= 10)
        N = bool(n1 and 10 <= ncg <= 300 and n1[4] >= 20000 and 1 <= n1[3] <= 10)
        if not (A or N): continue
        e = n1[3] if n1 else al
        hi = max([x[1] for x in (ah, n1) if x])
        av = sorted(b["v"] for b in (R[x] for x in ds[max(0, i - 20):i])); med = av[len(av) // 2] or 1
        sc = lambda x: S[x]["c"] if x in S else None
        fs = f.get(d); rs = 0
        for x in ds[max(0, i - 40):i + 1]:
            if fs and f.get(x) and f[x] / fs > 1.5: rs = 1
        row = dict(s=s, d=str(d), A=int(A), N=int(N), c=c, e=e, day=(sc(d) / sc(ds[i - 1]) - 1) * 100 if sc(d) and sc(ds[i - 1]) else 0,
                   r5=(sc(d) / sc(ds[i - 5]) - 1) * 100 if sc(d) and sc(ds[i - 5]) else 0, ahc=ahc, ahd=ah[4] if ah else 0, nc=ncg, nd=n1[4] if n1 else 0,
                   hold=e / hi * 100, tot=(e / c - 1) * 100, rv=R[d]["v"] / med, dd=R[d]["v"] * c, rs=rs)
        t = nx.get(d); g2 = AG.get((s, t)) if t else None
        if t and g2 and g2.get("rg") and t in f and fs and abs(f[t] / fs - 1) < 0.02:
            pm, rg, n2 = g2.get("pm"), g2["rg"], g.get("n2")
            P = [x for x in (n2, pm, rg) if x]
            row.update(op=(rg[0] / e - 1) * 100, cl=(rg[3] / e - 1) * 100, hi=(max(x[1] for x in P) / e - 1) * 100, lo=(min(x[2] for x in P) / e - 1) * 100,
                       rhi=(rg[1] / rg[0] - 1) * 100, rcl=(rg[3] / rg[0] - 1) * 100)
        E.append(row)
print("SX events", len(E), "with outcome", sum("cl" in x for x in E), round(time.time() - T0))
def news(x):
    if time.time() - T0 > 26 * 60: return
    d = datetime.fromisoformat(x["d"]).replace(tzinfo=NY)
    j = api(D + "/v1beta1/news", dict(symbols=x["s"], limit=5, start=(d + timedelta(hours=8)).isoformat(), end=(d + timedelta(hours=23, minutes=30)).isoformat()))
    x["nw"] = sum(len(n["symbols"]) <= 3 for n in j.get("news", []))
with ThreadPoolExecutor(6) as ex: list(ex.map(news, E))
for x in E:
    for k, v in x.items():
        if isinstance(v, float): x[k] = round(v, 3)
b = base64.b64encode(gzip.compress(json.dumps(E).encode())).decode()
for i, p in enumerate(ch(b, 4000)): print("SXB %04d %s" % (i, p))
print("SX done", round(time.time() - T0))
