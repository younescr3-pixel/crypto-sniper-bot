"""تجربة على أيام سابقة: شمعة انطلاق بعد تجميع واضح (ساعة إلى 6 ساعات) — ما يرسل أي تنبيه"""
import os, json, time, threading, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import numpy as np, pandas as pd
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
NDAYS = int(os.environ.get("NDAYS", "60"))
WS = (360, 960, 1920, 2880, 4800, 9600)   # 6 ساعات ثم 1، 2، 3، 5، 10 أيام تداول
_l = threading.Lock(); _next = [0.0]
def log(*a): print(*a, flush=True)
def get(url, p):
    last = None
    for k in range(7):
        with _l:                                   # ≤ 130 طلب بالدقيقة عشان ما نزاحم البوت
            w = max(0, _next[0] - time.time()); _next[0] = max(time.time(), _next[0]) + 0.46
        time.sleep(w)
        try:
            with urllib.request.urlopen(urllib.request.Request(url + "?" + urllib.parse.urlencode(p), headers=H), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404, 422): raise
        except Exception as e:
            last = e
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"فشل الطلب: {last}")       # ما نكمل ببيانات ناقصة بصمت
def bars(syms, tf, s, e):
    out, tok = {}, None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": tf, "start": s, "end": e, "feed": "sip", "limit": 10000, "adjustment": "split"}
        if tok: p["page_token"] = tok
        d = get("https://data.alpaca.markets/v2/stocks/bars", p)
        for k, v in (d.get("bars") or {}).items(): out.setdefault(k, []).extend(v)
        tok = d.get("next_page_token")
        if not tok: return out
def assets():
    for b in ("https://paper-api.alpaca.markets", "https://api.alpaca.markets"):
        try:
            a = get(b + "/v2/assets", {"status": "active", "asset_class": "us_equity"})
            return [x["symbol"] for x in a if x["symbol"].isalpha() and x["exchange"] in ("NASDAQ", "NYSE", "AMEX")
                    and x.get("tradable") and not any(w in x["name"].lower() for w in ("warrant", " etf", " right", " unit"))]
        except Exception as e: log("assets", b, e)
    raise SystemExit("no assets")
def sim(o, h, l, c, i, end, ent, start, stop, tp):
    """أول ما يوصل: وقف أو هدف (لو بنفس الدقيقة نحسبها وقف)"""
    for j in range(start, end):
        if l[j] <= stop: return min(stop, o[j]) / ent - 1 if j > start else stop / ent - 1
        if h[j] >= tp: return tp / ent - 1
    return c[end - 1] / ent - 1
def work(sym, bs, days):
    t = pd.to_datetime([b["t"] for b in bs], utc=True).tz_convert("America/New_York")
    mn = t.hour.values * 60 + t.minute.values; dd = np.array([days.get(x, -1) for x in t.strftime("%Y-%m-%d")])
    ok = (mn >= 240) & (mn < 1200) & (dd >= 0)
    a = np.array([[b["o"], b["h"], b["l"], b["c"], b["v"]] for b in bs], float)[ok]
    if len(a) < 60: return []
    mn, dd, t = mn[ok], dd[ok], t[ok]; tm = dd * 960 + mn - 240
    o, h, l, c, v = a.T; R = []
    body = np.maximum(c / o, np.r_[1, c[1:] / c[:-1]]) - 1
    for i in np.flatnonzero((body >= 0.03) & (c > o)):
        if i < 12 or i + 2 >= len(c) or dd[i] < 2: continue
        pcl = c[i - 1]
        if not 1.0 <= pcl <= 3.0 or c[i] * v[i] < 5000 or c[i] <= h[i - 10:i].max(): continue
        r = dict(sym=sym, t=t[i].strftime("%Y-%m-%d %H:%M"), day=int(dd[i]), m=int(mn[i]), o=o[i], h=h[i], l=l[i], c=c[i], v=v[i], pcl=pcl, body=body[i] * 100)
        # ===== الشرط الحالي في البوت (check_launch) =====
        P = slice(i - 10, i); ph = h[P].max(); ext = not 570 <= mn[i] < 960
        n30 = slice(max(0, i - 30), i)
        r["cur"] = bool(c[i] >= ph * 1.03 and ((h[P] - l[P]) <= c[P] * .001).sum() < 8 and tm[i] - tm[i - 10] <= (240 if ext else 20)
                        and ((h[P] - l[P]) / c[P]).mean() * 100 <= 1.5 and ph <= o[i] * 1.03 and dd[i - 10] == dd[i]
                        and c[i - 1] >= c[n30][0] * .97 and h[n30].max() / l[n30].min() - 1 <= .08)
        # ===== وصف التجميع لكل مدة =====
        for W in WS:
            j = np.searchsorted(tm, tm[i] - W); k = f"w{W}_"
            n = i - j; r[k + "n"] = n
            if n < 6 or tm[j] > tm[i] - W * .8: r[k + "rng"] = np.nan; continue
            hi, lo = h[j:i].max(), l[j:i].min(); mid = tm[i] - W / 2; q = np.searchsorted(tm, mid)
            r[k + "rng"] = (hi / lo - 1) * 100; r[k + "hi"] = hi; r[k + "qr"] = (np.quantile(c[j:i], .99) / np.quantile(c[j:i], .01) - 1) * 100; r[k + "q99"] = np.quantile(c[j:i], .99); r[k + "lo"] = lo
            r[k + "drift"] = (np.median(c[max(j, i - max(3, n // 5)):i]) / np.median(c[j:j + max(3, n // 5)]) - 1) * 100
            r[k + "lows"] = (l[q:i].min() / l[j:q].min() - 1) * 100 if j < q < i else np.nan
            r[k + "vpm"] = v[j:i].sum() / W
            for B in (960, 2880, 4800):                 # وش كان قبل التجميع
                g = np.searchsorted(tm, tm[j] - B)
                r[f"{k}pre{B}"] = (np.median(c[j:i]) / h[g:j].max() - 1) * 100 if j - g >= 3 else np.nan
        # ===== وش صار بعدها (نفس اليوم) =====
        end = np.searchsorted(tm, (dd[i] + 1) * 960); e60 = min(end, np.searchsorted(tm, tm[i] + 61))
        if e60 <= i + 1: continue
        r["f60h"] = (h[i + 1:e60].max() / c[i] - 1) * 100; r["f60l"] = (l[i + 1:e60].min() / c[i] - 1) * 100
        r["fdh"] = (h[i + 1:end].max() / c[i] - 1) * 100
        ent = o[i + 1]; r["mkt10"] = sim(o, h, l, c, i, e60, ent, i + 1, ent * .93, ent * 1.10) * 100
        r["mkt5"] = sim(o, h, l, c, i, e60, ent, i + 1, ent * .95, ent * 1.05) * 100
        b0 = min(o[i], pcl); en = (b0 + c[i]) / 2; e15 = min(e60, np.searchsorted(tm, tm[i] + 16))
        f = np.flatnonzero(l[i + 1:e15] <= en)       # أمر البوت: نص الشمعة، هدف 1 = إغلاق الشمعة
        r["lim"] = np.nan
        if len(f):
            f = i + 1 + f[0]; st = max(b0 * .995, en * .93)
            r["lim"] = (st / en - 1) * 100 if l[f] <= st else (sim(o, h, l, c, i, e60, en, f + 1, st, c[i]) * 100 if f + 1 < e60 else (c[f] / en - 1) * 100)
        R.append(r)
    return R
t0 = time.time(); A = assets(); log("assets", len(A))
now = datetime.now(timezone.utc); s = (now - timedelta(days=int(NDAYS * 1.6) + 8)).strftime("%Y-%m-%d"); e = (now - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
D = {}
with ThreadPoolExecutor(4) as ex:
    for d in ex.map(lambda k: bars(A[k:k + 200], "1Day", s, e), range(0, len(A), 200)): D.update(d)
al = sorted({b["t"][:10] for x in D.values() for b in x})[-NDAYS:]; days = {x: i for i, x in enumerate(al)}
U = []
for k, x in D.items():
    x = [b for b in x if b["t"][:10] in days]
    if len(x) >= 5 and np.mean([b["v"] for b in x]) >= 100000 and any(b["l"] <= 3.05 and b["h"] >= 1.0 for b in x): U.append(k)
U.sort(); log("days", al[0], al[-1], len(al), "universe", len(U), f"{time.time()-t0:.0f}s")
def job(k):
    b = bars(U[k:k + 25], "1Min", al[0] + "T00:00:00Z", e); out = []; n = 0
    for s_, x in b.items(): n += len(x); out += work(s_, x, days)
    return out, n
R, N = [], 0
with ThreadPoolExecutor(4) as ex:
    for q, (r, n) in enumerate(ex.map(job, range(0, len(U), 25))):
        R += r; N += n
        if q % 10 == 0: log(q, len(R), N, f"{time.time()-t0:.0f}s")
X = pd.DataFrame(R); X.round(4).to_csv("base_days.csv.gz", index=False)
log("events", len(X), "bars", N, "current rule", int(X.cur.sum()), f"{time.time()-t0:.0f}s")
