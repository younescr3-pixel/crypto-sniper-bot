"""
بحث: وش الصفات اللي كانت في الأسهم قبل ما تطير 100% فوق في يوم واحد؟
- الأسهم: كل الأسهم الأمريكية اللي سعرها الحين تحت 10$ وحجمها المتوسط > 100 ألف سهم
- الحدث: يوم وصل فيه أعلى سعر لضعف إغلاق أمس (+100%) — النسبة ما تتأثر بالتقسيم العكسي
- المقارنة: أيام عادية عشوائية من نفس الأسهم
"""
import os, sys, json, time, random, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf

NY = ZoneInfo("America/New_York")
RUN_X = float(os.getenv("RUN_X", "2.0"))           # High / إغلاق أمس
PERIOD = os.getenv("PERIOD", "2y")
CTRL_PER_SYM = 3
random.seed(7)
AK, AS = os.getenv("ALPACA_KEY", ""), os.getenv("ALPACA_SECRET", "")


def log(*a):
    print(*a, flush=True)


# ---------- 1) الأسهم ----------
def universe():
    from yfinance import EquityQuery as Q
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.1, 10]),
                  Q("gt", ["avgdailyvol3m", 100_000])])
    syms = []
    for off in range(0, 4000, 250):
        try:
            res = yf.screen(q, offset=off, size=250, sortField="avgdailyvol3m", sortAsc=False)
        except Exception as e:
            log("screen fail", e); break
        qs = res.get("quotes", [])
        syms += [x["symbol"] for x in qs if x.get("symbol", "").isalpha()]
        if len(qs) < 250:
            break
    return sorted(set(syms))


# ---------- 2) الصفات قبل اليوم i ----------
def base_days(h, l, i, band):
    hi, lo, n = 0.0, 1e18, 0
    for j in range(i - 1, max(-1, i - 250), -1):
        hh, ll = max(hi, h[j]), min(lo, l[j])
        if ll <= 0 or (hh / ll - 1) * 100 > band:
            break
        hi, lo, n = hh, ll, n + 1
    return n


def feats(df, i):
    o, h, l, c, v = (df[k].values.astype(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    pc = c[i - 1]
    if pc <= 0:
        return None
    mv = lambda a, b: float(np.mean(v[a:b])) if b > a else 0.0
    f = {
        "gap": (o[i] / pc - 1) * 100,
        "ret5": (pc / c[i - 6] - 1) * 100,
        "ret20": (pc / c[i - 21] - 1) * 100,
        "ret60": (pc / c[i - 61] - 1) * 100,
        "range10": (h[i - 10:i].max() / max(l[i - 10:i].min(), 1e-9) - 1) * 100,
        "range20": (h[i - 20:i].max() / max(l[i - 20:i].min(), 1e-9) - 1) * 100,
        "base10": base_days(h, l, i, 10),
        "base15": base_days(h, l, i, 15),
        "base25": base_days(h, l, i, 25),
        "vol_dry": mv(i - 5, i) / max(mv(i - 60, i - 5), 1),
        "rvol_prev": v[i - 1] / max(mv(i - 21, i - 1), 1),
        "prior_run": int(any(h[j] / c[j - 1] >= 1.5 for j in range(max(1, i - 120), i) if c[j - 1] > 0)),
        "from_low250": (pc / max(l[max(0, i - 250):i].min(), 1e-9) - 1) * 100,
        "from_high250": (pc / max(h[max(0, i - 250):i].max(), 1e-9) - 1) * 100,
        "dollar20": float(np.mean(c[i - 20:i] * v[i - 20:i])),
        "price": pc,
        # وصف اليوم نفسه (مو للتوقع)
        "day_rvol": v[i] / max(mv(i - 21, i - 1), 1),
        "day_high_x": h[i] / pc,
        "day_close_x": c[i] / pc,
    }
    return f


# ---------- 3) أخبار Alpaca حول اليوم ----------
def news_count(sym, day):
    if not AK:
        return None
    d = pd.Timestamp(day).date()
    start = datetime.combine(d - timedelta(days=1), datetime.min.time(), NY).replace(hour=16)
    end = datetime.combine(d, datetime.min.time(), NY).replace(hour=10, minute=30)
    q = urllib.parse.urlencode({"symbols": sym, "start": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "end": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 50})
    req = urllib.request.Request("https://data.alpaca.markets/v1beta1/news?" + q,
                                 headers={"APCA-API-KEY-ID": AK, "APCA-API-SECRET-KEY": AS})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return len(json.loads(r.read().decode()).get("news", []))
        except Exception:
            time.sleep(2)
    return None


def float_of(sym, cache={}):
    if sym not in cache:
        try:
            info = yf.Ticker(sym).info
            cache[sym] = info.get("floatShares") or info.get("sharesOutstanding") or np.nan
        except Exception:
            cache[sym] = np.nan
    return cache[sym]


def main():
    syms = universe()
    log("universe:", len(syms))
    rows = []
    total_days = 0
    for k in range(0, len(syms), 200):
        chunk = syms[k:k + 200]
        try:
            data = yf.download(chunk, period=PERIOD, interval="1d", group_by="ticker", auto_adjust=False,
                               progress=False, threads=True)
        except Exception as e:
            log("dl fail", e); continue
        for s in chunk:
            try:
                df = (data[s] if isinstance(data.columns, pd.MultiIndex) else data).dropna()
            except Exception:
                continue
            if len(df) < 130:
                continue
            h, c = df["High"].values.astype(float), df["Close"].values.astype(float)
            total_days += len(df) - 61
            ev = [i for i in range(61, len(df)) if c[i - 1] > 0 and h[i] / c[i - 1] >= RUN_X]
            # نشيل الأحداث المتلاصقة (نفس الموجة) — ناخذ أول يوم بس
            ev2 = [i for n, i in enumerate(ev) if n == 0 or i - ev[n - 1] > 5]
            for i in ev2:
                f = feats(df, i)
                if f:
                    rows.append(dict(sym=s, day=str(df.index[i].date()), runner=1, **f))
            calm = [i for i in range(61, len(df)) if c[i - 1] > 0 and h[i] / c[i - 1] < 1.3]
            for i in random.sample(calm, min(CTRL_PER_SYM, len(calm))):
                f = feats(df, i)
                if f:
                    rows.append(dict(sym=s, day=str(df.index[i].date()), runner=0, **f))
        log(f"chunk {k // 200 + 1}: rows {len(rows)} (runners {sum(r['runner'] for r in rows)})")
        time.sleep(1)
    D = pd.DataFrame(rows)
    R, C = D[D.runner == 1], D[D.runner == 0]
    log(f"\nRUNNERS (high >= {RUN_X}x prev close): {len(R)} events in {R.sym.nunique()} stocks | controls {len(C)}")

    # فلوت + أخبار على عينة
    samp_r = R.sample(min(len(R), 400), random_state=1)
    samp_c = C.sample(min(len(C), 400), random_state=1)
    S = pd.concat([samp_r, samp_c])
    log("fetching float/news for", len(S))
    fl, nw = [], []
    for n, (_, r) in enumerate(S.iterrows()):
        fl.append(float_of(r.sym))
        nw.append(news_count(r.sym, r.day))
        time.sleep(0.3)
        if n % 100 == 0:
            log(" ..", n)
    S = S.assign(float_m=np.array(fl, dtype=float) / 1e6, news=nw)
    D.to_csv("runners_all.csv", index=False)
    S.to_csv("runners_sample.csv", index=False)

    # ---------- ملخص ----------
    def cmp(name, ser_r, ser_c):
        log(f"{name:14s} runners median {np.nanmedian(ser_r):8.2f} | normal median {np.nanmedian(ser_c):8.2f}")

    log("\n=== MEDIANS (قبل اليوم) ===")
    for k in ["gap", "ret5", "ret20", "ret60", "range10", "range20", "base10", "base15", "base25", "vol_dry",
              "rvol_prev", "from_low250", "from_high250", "dollar20", "price"]:
        cmp(k, R[k], C[k])
    cmp("float_m", S[S.runner == 1].float_m, S[S.runner == 0].float_m)
    cmp("news", pd.to_numeric(S[S.runner == 1].news), pd.to_numeric(S[S.runner == 0].news))
    log("\n=== DAY ITSELF (runners) ===")
    for k in ["day_rvol", "day_high_x", "day_close_x"]:
        log(f"{k:14s} median {R[k].median():.2f} | p25 {R[k].quantile(.25):.2f} | p75 {R[k].quantile(.75):.2f}")

    log("\n=== RULES: share of runners vs normal days, lift ===")
    def rule(name, mr, mc):
        a, b = float(np.mean(mr)) * 100, float(np.mean(mc)) * 100
        log(f"{name:38s} runners {a:5.1f}% | normal {b:5.1f}% | lift {a / max(b, 0.1):5.1f}x")
    rule("gap >= 20%", R.gap >= 20, C.gap >= 20)
    rule("gap >= 50%", R.gap >= 50, C.gap >= 50)
    rule("gap <= 5% (no gap)", R.gap <= 5, C.gap <= 5)
    rule("base10 >= 3 days", R.base10 >= 3, C.base10 >= 3)
    rule("base15 >= 5 days", R.base15 >= 5, C.base15 >= 5)
    rule("base25 >= 10 days", R.base25 >= 10, C.base25 >= 10)
    rule("ret20 <= -20% (falling before)", R.ret20 <= -20, C.ret20 <= -20)
    rule("ret20 >= +20% (rising before)", R.ret20 >= 20, C.ret20 >= 20)
    rule("vol_dry <= 0.7 (volume dried)", R.vol_dry <= 0.7, C.vol_dry <= 0.7)
    rule("rvol_prev >= 2 (volume day before)", R.rvol_prev >= 2, C.rvol_prev >= 2)
    rule("prior_run (1.5x in 6 months)", R.prior_run == 1, C.prior_run == 1)
    rule("from_high250 <= -80%", R.from_high250 <= -80, C.from_high250 <= -80)
    rule("price < 1", R.price < 1, C.price < 1)
    rule("price 1-3", (R.price >= 1) & (R.price < 3), (C.price >= 1) & (C.price < 3))
    rule("dollar20 < 200k", R.dollar20 < 2e5, C.dollar20 < 2e5)
    SR, SC = S[S.runner == 1], S[S.runner == 0]
    rule("float < 5M", SR.float_m < 5, SC.float_m < 5)
    rule("float < 10M", SR.float_m < 10, SC.float_m < 10)
    rule("float < 20M", SR.float_m < 20, SC.float_m < 20)
    nr, nc = pd.to_numeric(SR.news), pd.to_numeric(SC.news)
    rule("news (prev 16:00 -> 10:30)", nr >= 1, nc >= 1)
    rule("news AND float < 10M", (nr >= 1) & (SR.float_m < 10), (nc >= 1) & (SC.float_m < 10))
    rule("news AND gap >= 20%", (nr >= 1) & (SR.gap >= 20), (nc >= 1) & (SC.gap >= 20))
    rule("float<10M AND gap>=20%", (SR.float_m < 10) & (SR.gap >= 20), (SC.float_m < 10) & (SC.gap >= 20))
    rule("news & float<10M & gap>=20%", (nr >= 1) & (SR.float_m < 10) & (SR.gap >= 20),
         (nc >= 1) & (SC.float_m < 10) & (SC.gap >= 20))
    # كم من الأيام اللي فيها الشروط صارت انفجار؟ (تقدير على كل الأيام: نسبة الحدث الأساسية)
    log(f"\nbase rate: {len(R)} runner days out of {total_days} stock-days = 1 in {total_days // max(1, len(R))}")
    log("\nTOP 25 RUNNERS:")
    log(R.sort_values("day_high_x", ascending=False).head(25)[["sym", "day", "price", "gap", "day_high_x",
                                                               "day_close_x", "base15", "ret20"]].to_string(index=False))


if __name__ == "__main__":
    main()
