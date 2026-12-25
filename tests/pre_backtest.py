"""تجربة: خط عرضي أسبوع–3 أسابيع، وتنبيه قبل الانفجار (شموع يومية، سنة). ما يرسل أي تنبيه"""
src = open("tests/base_backtest.py").read().split("t0 = time.time(); A =")[0]; exec(src)
t0 = time.time(); A = assets(); now = datetime.now(timezone.utc)
s = (now - timedelta(days=460)).strftime("%Y-%m-%d"); e = (now - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
def raw(syms):
    out, tok = {}, None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": "1Day", "start": s, "end": e, "feed": "sip", "limit": 10000, "adjustment": "raw"}
        if tok: p["page_token"] = tok
        d = get("https://data.alpaca.markets/v2/stocks/bars", p)
        for k, v in (d.get("bars") or {}).items(): out.setdefault(k, []).extend(v)
        tok = d.get("next_page_token")
        if not tok: return out
D = {}
with ThreadPoolExecutor(4) as ex:
    for d in ex.map(lambda k: raw(A[k:k + 100]), range(0, len(A), 100)): D.update(d)
U = sorted(k for k, x in D.items() if len(x) >= 60 and any(1 <= b["c"] <= 3 for b in x) and np.mean([b["v"] for b in x[-60:]]) >= 50000)
log("universe", len(U), f"{time.time()-t0:.0f}s"); J = {}
with ThreadPoolExecutor(4) as ex:
    for d in ex.map(lambda k: bars(U[k:k + 100], "1Day", s, e), range(0, len(U), 100)): J.update(d)
F = []
for k in U:
    a = pd.DataFrame(J.get(k, [])); r = pd.DataFrame(D[k])
    if len(a) < 60: continue
    a = a.merge(r[["t", "c"]].rename(columns={"c": "raw"}), on="t"); o, h, l, c, v = (a[x].astype(float) for x in "ohlcv")
    X = pd.DataFrame({"sym": k, "t": a.t.str[:10], "raw": a.raw, "c": c, "v": v, "chg": (c / c.shift() - 1) * 100, "clv": (c - l) / (h - l).clip(lower=1e-9), "dol": (c * v).rolling(10).mean()})
    for N in (5, 10, 15):                         # التجميع = الأيام اللي قبل اليوم، واليوم نفسه منفصل
        hi, lo = h.shift().rolling(N).max(), l.shift().rolling(N).min(); m = c.shift().rolling(N).median(); hf = max(2, N // 3)
        X[f"r{N}"] = (hi / lo - 1) * 100; X[f"pos{N}"] = (c - lo) / (hi - lo); X[f"brk{N}"] = (c / hi - 1) * 100
        X[f"dr{N}"] = (c.shift().rolling(hf).median() / c.shift(N - hf + 1).rolling(hf).median() - 1) * 100
        X[f"pre{N}"] = (m / c.shift(N + 1).rolling(20).max() - 1) * 100; X[f"vx{N}"] = v / v.shift().rolling(N).mean()
    X["o1"] = (o.shift(-1) / c - 1) * 100
    for K in (1, 3, 5): X[f"f{K}"] = (h[::-1].rolling(K).max()[::-1].shift(-1) / c - 1) * 100; X[f"d{K}"] = (l[::-1].rolling(K).min()[::-1].shift(-1) / c - 1) * 100
    O, Hh, L, C = o.values, h.values, l.values, c.values; res = np.full(len(a), np.nan)
    for i in range(len(a) - 5):
        en = O[i + 1]; st, tp = en * .93, en * 1.15; x = C[i + 5] / en - 1
        for j in range(i + 1, i + 6):
            if L[j] <= st: x = min(st, O[j]) / en - 1; break
            if Hh[j] >= tp: x = max(tp, O[j]) / en - 1; break
        res[i] = x * 100
    X["sim"] = res; F.append(X[X.raw.between(1, 3) & (X.index >= 36)])
X = pd.concat(F); X.round(3).to_csv("pre_days.csv.gz", index=False); log("rows", len(X), X.sym.nunique(), X.t.min(), X.t.max(), f"{time.time()-t0:.0f}s")
