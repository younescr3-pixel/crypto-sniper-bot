"""
بحث: أسهم فيها تجميع مضارب ← كم نسبة إنها تطير الأسبوع الجاي؟
- الأسهم: سعرها الحين بين 0.70$ و 5$ (حجم متوسط > 100 ألف)
- كل نهاية أسبوع في آخر سنتين: نحسب علامات التجميع + بصمة الطيران
- الطيران: أعلى سعر في الأسبوع الجاي ≥ +50% (و +100%) عن إغلاق الجمعة
- وبالأخير: قائمة هذا الأسبوع مع نسبة الطيران المتوقعة لكل سهم
"""
import time
import numpy as np
import pandas as pd
import yfinance as yf
from yfinance import EquityQuery as Q


def log(*a):
    print(*a, flush=True)


def universe():
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.70, 5]), Q("gt", ["avgdailyvol3m", 100_000])])
    out = {}
    for off in range(0, 3000, 250):
        try:
            res = yf.screen(q, offset=off, size=250, sortField="avgdailyvol3m", sortAsc=False)
        except Exception as e:
            log("screen fail", e); break
        qs = res.get("quotes", [])
        for x in qs:
            s = x.get("symbol", "")
            if s.isalpha():
                out[s] = float(x.get("sharesOutstanding") or 0)
        if len(qs) < 250:
            break
    return out


def weekly_features(df, shares):
    """ترجع جدول: صف لكل جمعة فيه العلامات + هل طار الأسبوع اللي بعده"""
    o, h, l, c, v = (df[k].astype(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    v = v.replace(0, np.nan)
    avg50 = v.shift(1).rolling(50, min_periods=30).mean()
    avg20 = v.shift(1).rolling(20, min_periods=15).mean()
    ret = c.pct_change() * 100
    rng = (h - l).replace(0, np.nan)
    pos = (c - l) / rng
    # يوم تجميع: حجم ≥ 2× المعتاد والسعر ما تحرك كثير وسكّر في النص العلوي
    acc = ((v >= 2 * avg50) & (ret.abs() <= 5) & (pos >= 0.5)).astype(int)
    acc10 = acc.rolling(10).sum()
    low5 = l.rolling(5).min()
    low5_prev = l.shift(5).rolling(5).min()
    rising_lows = (low5 >= low5_prev).astype(int)
    vol_dry = v.rolling(5).mean() / v.shift(5).rolling(45).mean()            # الحجم آخر أسبوع ÷ قبله
    spike3 = v.rolling(3).max() / avg20                                        # أعلى حجم آخر 3 أيام ÷ المعتاد
    range10 = (h.rolling(10).max() / l.rolling(10).min() - 1) * 100
    ret20 = (c / c.shift(20) - 1) * 100
    ret5 = (c / c.shift(5) - 1) * 100
    from_high = (c / h.rolling(250, min_periods=120).max() - 1) * 100
    run_day = (h / c.shift(1) >= 1.5).astype(int)
    prior_run = run_day.shift(1).rolling(120, min_periods=60).max()
    dollar20 = (c * v).rolling(20).mean()
    up_vol = (v.where(c > o)).rolling(10).sum() / v.rolling(10).sum()         # نسبة حجم الشموع الخضراء
    fut_hi = h.shift(-1).rolling(5).max().shift(-4)                            # أعلى سعر في الـ 5 أيام الجاية
    fut_cl = c.shift(-5)
    D = pd.DataFrame({
        "close": c, "acc10": acc10, "rising_lows": rising_lows, "vol_dry": vol_dry, "spike3": spike3,
        "range10": range10, "ret20": ret20, "ret5": ret5, "from_high": from_high, "prior_run": prior_run,
        "dollar20": dollar20, "up_vol": up_vol,
        "fwd_hi": (fut_hi / c - 1) * 100, "fwd_cl": (fut_cl / c - 1) * 100,
    })
    D["shares_m"] = shares / 1e6 if shares else np.nan
    fri = D[D.index.day_of_week == 4]
    return fri


def main():
    t0 = time.time()
    uni = universe()
    syms = sorted(uni)
    log("stocks $0.70-$5:", len(syms))
    rows, latest, raw = [], [], {}
    for k in range(0, len(syms), 200):
        chunk = syms[k:k + 200]
        try:
            data = yf.download(chunk, period="2y", interval="1d", group_by="ticker", auto_adjust=False,
                               progress=False, threads=True)
        except Exception as e:
            log("dl fail", e); continue
        for s in chunk:
            try:
                df = (data[s] if isinstance(data.columns, pd.MultiIndex) else data).dropna()
            except Exception:
                continue
            if len(df) < 150:
                continue
            raw[s] = df
            W = weekly_features(df, uni.get(s))
            W = W.assign(sym=s)
            last = W.iloc[-1:]
            if len(last):
                latest.append(last)
            rows.append(W.dropna(subset=["fwd_hi", "acc10", "from_high", "prior_run", "spike3"]))
        log(f"chunk {k // 200 + 1}: {time.time() - t0:.0f}s")
        time.sleep(1)
    D = pd.concat(rows)
    D = D[D.close.between(0.5, 7)]
    D["run50"] = (D.fwd_hi >= 50).astype(int)
    D["run100"] = (D.fwd_hi >= 100).astype(int)
    base50, base100 = D.run50.mean() * 100, D.run100.mean() * 100
    log(f"\nstock-weeks: {len(D)} | base rate: +50% next week {base50:.2f}% | +100% {base100:.2f}%")

    def show(name, m):
        sub = D[m]
        if len(sub) < 30:
            log(f"{name:42s} n={len(sub):6d} (قليل)"); return
        a, b = sub.run50.mean() * 100, sub.run100.mean() * 100
        log(f"{name:42s} n={len(sub):6d} | +50%: {a:5.2f}% (x{a / base50:4.1f}) | +100%: {b:5.2f}% (x{b / max(base100, 0.01):4.1f})")

    log("\n=== كل علامة لحالها ===")
    show("acc10 >= 2 (2+ accumulation days)", D.acc10 >= 2)
    show("acc10 >= 3", D.acc10 >= 3)
    show("rising lows", D.rising_lows == 1)
    show("vol dry (last week < 0.6x)", D.vol_dry < 0.6)
    show("spike3 >= 3 (volume spike last 3 days)", D.spike3 >= 3)
    show("spike3 >= 10", D.spike3 >= 10)
    show("up_vol >= 0.65 (green candles volume)", D.up_vol >= 0.65)
    show("range10 <= 15% (tight)", D.range10 <= 15)
    show("ret20 <= -30% (fell)", D.ret20 <= -30)
    show("ret5 >= 20% (already moving)", D.ret5 >= 20)
    show("from_high <= -80%", D.from_high <= -80)
    show("from_high <= -95%", D.from_high <= -95)
    show("prior_run (1.5x day in 6m)", D.prior_run == 1)
    show("shares < 10M", D.shares_m < 10)
    show("shares < 5M", D.shares_m < 5)
    show("price < 1.5", D.close < 1.5)

    # نقاط: كل علامة إيجابية = نقطة
    sig = {
        "float<10M": D.shares_m < 10, "crash-80": D.from_high <= -80, "prior_run": D.prior_run == 1,
        "acc2": D.acc10 >= 2, "spike3": D.spike3 >= 3, "upvol": D.up_vol >= 0.65,
    }
    D["score"] = sum(m.astype(int) for m in sig.values())
    log("\n=== نسبة الطيران حسب عدد العلامات (" + ", ".join(sig) + ") ===")
    tab = D.groupby("score").agg(n=("run50", "size"), p50=("run50", "mean"), p100=("run100", "mean"))
    for sc, r in tab.iterrows():
        log(f"score {sc}: n={int(r.n):6d} | +50%: {r.p50 * 100:5.2f}% | +100%: {r.p100 * 100:5.2f}%")
    log("\n=== أقوى تركيبات ===")
    show("float<10M & crash & prior_run", sig["float<10M"] & sig["crash-80"] & sig["prior_run"])
    show("float<10M & crash & prior_run & spike3", sig["float<10M"] & sig["crash-80"] & sig["prior_run"] & sig["spike3"])
    show("float<10M & acc2 & spike3", sig["float<10M"] & sig["acc2"] & sig["spike3"])
    show("float<10M & prior_run & acc2", sig["float<10M"] & sig["prior_run"] & sig["acc2"])
    show("float<5M & prior_run & spike3", (D.shares_m < 5) & sig["prior_run"] & sig["spike3"])
    show("all 6", D.score == 6)
    show("score >= 5", D.score >= 5)
    # خطر: كم مرة نزل 20%+ الأسبوع الجاي
    for sc in sorted(D.score.unique()):
        s_ = D[D.score == sc]
        log(f"score {sc}: fell 20%+ by next Friday: {np.mean(s_.fwd_cl <= -20) * 100:.1f}%")

    # ===== قائمة هذا الأسبوع =====
    L = pd.concat(latest)
    L = L[L.close.between(0.70, 5)]
    L["score"] = ((L.shares_m < 10).astype(int) + (L.from_high <= -80).astype(int) + (L.prior_run == 1).astype(int)
                  + (L.acc10 >= 2).astype(int) + (L.spike3 >= 3).astype(int) + (L.up_vol >= 0.65).astype(int))
    p = tab.p50.to_dict(); p1 = tab.p100.to_dict()
    L["p50"] = L.score.map(p) * 100; L["p100"] = L.score.map(p1) * 100
    L = L.sort_values(["score", "spike3"], ascending=False)
    log(f"\n=== قائمة الأسبوع الجاي (آخر جمعة {L.index.max().date()}) ===")
    log(L.head(25)[["sym", "close", "score", "p50", "p100", "shares_m", "from_high", "acc10", "spike3", "up_vol", "ret5"]]
        .round(2).to_string(index=False))
    # ===== اختبار ربح على سنتين: دخول أعمى الاثنين ↔ دخول عند كسر قمة الجمعة =====
    D["fri_hi"] = np.nan
    def trades(min_score, mode, tgt=30.0, stp=15.0, skip_pumped=False):
        out = []
        sub = D[(D.score >= min_score) & D.close.between(0.70, 5)]
        if skip_pumped:
            sub = sub[sub.ret5 < 50]
        for fri, r in sub.iterrows():
            df = raw.get(r.sym)
            if df is None:
                continue
            if fri not in df.index:
                continue
            fhi = float(df.loc[fri, "High"])
            wk = df[(df.index > fri) & (df.index <= fri + pd.Timedelta(days=7))]
            if len(wk) < 3:
                continue
            entry, i0 = None, None
            for i, (ix, b) in enumerate(wk.iterrows()):
                if mode == "blind":
                    entry, i0 = float(b["Open"]), i; break
                trig = fhi * 1.01
                if float(b["High"]) >= trig:
                    entry, i0 = max(float(b["Open"]), trig), i; break
            if entry is None:
                continue
            T_, S_ = entry * (1 + tgt / 100), entry * (1 - stp / 100)
            res = float(wk["Close"].iloc[-1]) / entry - 1
            for j, (ix, b) in enumerate(wk.iterrows()):
                if j < i0:
                    continue
                lo, hi_, cl = float(b["Low"]), float(b["High"]), float(b["Close"])
                if j == i0:                        # يوم الدخول: ما نعرف الترتيب ← نفترض الأسوأ بالإغلاق
                    if cl <= S_:
                        res = -stp / 100; break
                    if hi_ >= T_ and cl >= T_ * 0.9:
                        res = tgt / 100; break
                    continue
                if lo <= S_:
                    res = (min(float(b["Open"]), S_) / entry - 1); break
                if hi_ >= T_:
                    res = (max(float(b["Open"]), T_) / entry - 1); break
            out.append(res * 100)
        return np.array(out)
    log("\n=== اختبار ربح على سنتين (هدف +30% / وقف -15% / وإلا بيع الجمعة) ===")
    for ms in (3, 4):
        for mode in ("blind", "break"):
            for sp in (False, True):
                a = trades(ms, mode, skip_pumped=sp)
                if len(a):
                    log(f"score>={ms} | {'دخول أعمى الاثنين' if mode == 'blind' else 'كسر قمة الجمعة'}"
                        f"{' | بدون الطايرة 50%+' if sp else ''}: {len(a)} صفقة | رابحة {np.mean(a > 0) * 100:.0f}% | "
                        f"متوسط {a.mean():+.2f}% | وسيط {np.median(a):+.1f}%")
    for tgt, stp in ((20, 10), (50, 15), (50, 25), (100, 20)):
        a = trades(4, "break", tgt, stp, True)
        if len(a):
            log(f"score>=4 كسر قمة | هدف +{tgt}% وقف -{stp}%: {len(a)} صفقة | رابحة {np.mean(a > 0) * 100:.0f}% | متوسط {a.mean():+.2f}%")

    # ===== تجربة على أسبوع فات: القائمة من بيانات الجمعة 4 ديسمبر، والنتيجة 7-11 ديسمبر =====
    TEST_FRI = pd.Timestamp("2026-12-04")
    T = D[D.index == TEST_FRI].copy()
    T["score"] = ((T.shares_m < 10).astype(int) + (T.from_high <= -80).astype(int) + (T.prior_run == 1).astype(int)
                  + (T.acc10 >= 2).astype(int) + (T.spike3 >= 3).astype(int) + (T.up_vol >= 0.65).astype(int))
    T = T[(T.score >= 4) & T.close.between(0.70, 5)].sort_values(["score", "spike3"], ascending=False)
    log(f"\n=== تجربة الأسبوع اللي فات: قائمة الجمعة {TEST_FRI.date()} ({len(T)} سهم) ← وش صار 7-11 ديسمبر ===")
    res = []
    for _, r in T.iterrows():
        df = raw[r.sym]
        wk = df[(df.index > TEST_FRI) & (df.index <= TEST_FRI + pd.Timedelta(days=7))]
        if not len(wk):
            continue
        entry = float(wk["Open"].iloc[0])
        tgt, stp = entry * 1.30, entry * 0.85
        out, how = float(wk["Close"].iloc[-1]), "الجمعة"
        for _, b in wk.iterrows():
            if float(b["Low"]) <= stp:
                out, how = stp, "وقف -15%"; break
            if float(b["High"]) >= tgt:
                out, how = tgt, "هدف +30%"; break
        pl = (out / entry - 1) * 100
        hi = (float(wk["High"].max()) / entry - 1) * 100
        res.append(pl)
        log(f"{r.sym:6s} score {int(r.score)} | جمعة {r.close:.2f} → فتح الاثنين {entry:.2f} | أعلى {hi:+6.1f}% | "
            f"إغلاق الجمعة {(float(wk['Close'].iloc[-1]) / entry - 1) * 100:+6.1f}% | الصفقة: {how} {pl:+.1f}%")
    if res:
        a = np.array(res)
        log(f"\nالنتيجة: {len(a)} صفقة | رابحة {np.mean(a > 0) * 100:.0f}% | متوسط {a.mean():+.1f}% لكل صفقة | "
            f"1000$ موزعة بالتساوي ← {1000 * (1 + a.mean() / 100):.0f}$")
    log(f"\ndone {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
