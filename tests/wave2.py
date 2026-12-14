"""
بحث: سهم طار 30%+ ثم رجع لمنطقة الدعم — كم مرة ينفجر من جديد (قمة أعلى) وكم مرة يكسر الدعم؟
- آخر سنتين | أسهم 0.70$-5$ | بيانات Alpaca SIP (دقيقة) مع البري/الأفتر
- منطقتين نقارنهم:
  A) منطقة البوت: تصحيح 38%-62% من طلعة اليوم
  B) منطقتك: قمة أول شمعة انفجار (أول شمعة 5د جسمها 8%+) — "الدعم اللي انطلق منه"
- اللمس: بعد القمة بـ 15 دقيقة+، السعر ينزل للمنطقة (بدون نظر للمستقبل)
- النتيجة (لين نهاية اليوم التالي):
  💥 انفجار = قمة أعلى من قمة اليوم | ↗️ ارتداد = رجع نص المسافة للقمة | ❌ كسر = قفلت شمعة 15د تحت المنطقة بـ 3% قبل أي ارتداد
"""
import os, sys, json, time, random
from datetime import datetime, timedelta, timezone
import numpy as np, pandas as pd
sys.path.insert(0, "tests")
import h4_backtest as H

NY = H.NY
DAYS = int(os.environ.get("DAYS", "730"))
RUN = 30.0
MAX_EV = 3000


def daily_runs(uni, start, end):
    ev = []
    for k in range(0, len(uni), 100):
        b = H.bars(uni[k:k + 100], "1Day", start, end)
        for s, bb in b.items():
            d = H.to_df(bb)
            if len(d) < 25: continue
            pc = d["c"].shift(1); av = d["v"].rolling(20).mean().shift(1)
            for i in range(21, len(d)):
                p = pc.iloc[i]
                if 0.7 <= p <= 5 and d["h"].iloc[i] >= p * (1 + RUN / 100):
                    ev.append(dict(sym=s, day=d.index[i].date(), pc=float(p), avgv=float(av.iloc[i] or 0)))
        print(f"  daily {k + 100}/{len(uni)} events {len(ev)}", flush=True)
    return ev


def zone_fill(fut, px):
    return bool((fut["l"] <= px).any())


def analyse(e, m1):
    """m1: دقايق اليوم + اليوم التالي"""
    day = m1[m1.index.date == e["day"]]
    nxt = m1[m1.index.date > e["day"]]
    if len(day) < 60: return None
    pc = e["pc"]
    m5 = day.resample("5min").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna()
    # B) أول شمعة انفجار
    imp = m5[(m5["c"] / m5["o"] - 1) * 100 >= 8]
    lvlB = float(imp["c"].iloc[0]) if len(imp) else None
    hi, hi_t, out = -1, None, {}
    res = {}
    for zone in ("A", "B"):
        res[zone] = None
    # مشي دقيقة بدقيقة (بدون مستقبل)
    run_hi, run_hi_t = 0.0, None
    touched = {"A": None, "B": None}
    for t, r in day.iterrows():
        if r["h"] > run_hi:
            run_hi, run_hi_t = float(r["h"]), t
        if run_hi < pc * (1 + RUN / 100) or (t - run_hi_t) < pd.Timedelta(minutes=15):
            continue
        before = day[day.index <= run_hi_t]
        base = min(pc, float(before["l"].min()))
        rng = run_hi - base
        zA_hi, zA_lo = run_hi - 0.382 * rng, run_hi - 0.618 * rng
        if touched["A"] is None and r["l"] <= zA_hi:
            touched["A"] = (t, zA_hi, zA_lo, run_hi, run_hi_t, run_hi - 0.5 * rng)
        if lvlB and lvlB < run_hi * 0.9 and touched["B"] is None and r["l"] <= lvlB * 1.02 and imp.index[0] < run_hi_t:
            touched["B"] = (t, lvlB * 1.02, lvlB, run_hi, run_hi_t, lvlB * 1.02)
    for z, tch in touched.items():
        if not tch: continue
        t0, top, bot, H0, H0t, ent = tch
        fut = pd.concat([day[day.index > t0], nxt])
        f15 = fut.resample("15min").agg({"h": "max", "l": "min", "c": "last"}).dropna()
        half = bot + 0.5 * (H0 - bot)
        outcome, when = "⏳", None
        for tt, b in f15.iterrows():
            if b["c"] < bot * 0.97:
                outcome = "❌"; break
            if b["h"] > H0:
                outcome = "💥"; break
            if b["h"] >= half and outcome == "⏳":
                outcome = "↗️"   # نكمل نشوف يصير انفجار
        if outcome == "↗️":
            pass
        # تداول بسيط: دخول عند أعلى المنطقة، وقف إغلاق 15د تحت أسفلها بـ 3%، هدف نص المسافة للقمة
        entry = ent; stop = bot * 0.97; tgt = top + 0.5 * (H0 - top)
        hit = fut[fut["l"] <= ent]
        ff = fut[fut.index >= hit.index[0]] if len(hit) else fut.iloc[0:0]
        ff15 = ff.resample("15min").agg({"h": "max", "l": "min", "c": "last"}).dropna()
        pnl = None
        for tt, b in ff15.iterrows():
            if b["c"] < stop: pnl = (b["c"] / entry - 1) * 100; break
            if b["h"] >= tgt: pnl = (tgt / entry - 1) * 100; break
        if pnl is None and len(ff15): pnl = (float(ff15["c"].iloc[-1]) / entry - 1) * 100
        hs = bot * 0.95; pnl_hard = None                      # وقف ثابت (أمر وقف عند -5% تحت المنطقة)
        for tt, b in ff.iterrows():
            if b["l"] <= hs: pnl_hard = (hs / entry - 1) * 100; break
            if b["h"] >= tgt: pnl_hard = (tgt / entry - 1) * 100; break
        if pnl_hard is None and len(ff): pnl_hard = (float(ff["c"].iloc[-1]) / entry - 1) * 100
        upv = float(day[day.index <= H0t]["v"].sum())
        dnv = float(day[(day.index > H0t) & (day.index <= t0)]["v"].sum())
        out[z] = dict(sym=e["sym"], day=str(e["day"]), zone=z, outcome=outcome, pnl=pnl, pnl_hard=pnl_hard,
                      run=(H0 / pc - 1) * 100, retr=(H0 - bot) / H0 * 100,
                      mins_to_touch=(t0 - H0t).total_seconds() / 60,
                      dn_up_vol=dnv / upv if upv else np.nan, hour=t0.hour,
                      dollars=float((day["v"] * day["c"]).sum()), rvol=float(day["v"].sum() / e["avgv"]) if e["avgv"] else np.nan)
    return out


def main():
    end = datetime.now(timezone.utc) - timedelta(minutes=30)
    start = end - timedelta(days=DAYS)
    uni = H.universe()
    print("universe", len(uni), flush=True)
    ev = daily_runs(uni, start, end)
    random.seed(7)
    if len(ev) > MAX_EV: ev = random.sample(ev, MAX_EV)
    print("events", len(ev), flush=True)
    byday = {}
    for e in ev: byday.setdefault(e["day"], []).append(e)
    rows = []
    for n, (d, es) in enumerate(sorted(byday.items())):
        t0 = datetime(d.year, d.month, d.day, 4, 0, tzinfo=NY)
        b = H.bars(sorted({e["sym"] for e in es}), "1Min", t0, min(t0 + timedelta(days=4), end))
        for e in es:
            if e["sym"] not in b: continue
            m1 = H.to_df(b[e["sym"]])
            m1 = m1[(m1.index.hour >= 4) & (m1.index.hour < 20)]
            nd = sorted({x for x in m1.index.date if x > e["day"]})[:1]
            m1 = m1[(m1.index.date == e["day"]) | (np.isin(m1.index.date, nd))]
            try:
                r = analyse(e, m1)
            except Exception as ex:
                continue
            if r: rows += list(r.values())
        if n % 40 == 0: print(f"  day {n}/{len(byday)} rows {len(rows)}", flush=True)
    df = pd.DataFrame(rows); df.to_csv("wave2.csv", index=False)
    report(df)


def report(df):
    print("\n================ النتايج ================")
    for z, g in df.groupby("zone"):
        name = "A) منطقة البوت 38-62%" if z == "A" else "B) منطقتك: قمة أول شمعة انفجار"
        n = len(g); c = g["outcome"].value_counts()
        print(f"\n{name}: {n} مرة رجع للمنطقة")
        for k in ("💥", "↗️", "❌", "⏳"):
            print(f"   {k} {c.get(k, 0)} ({c.get(k, 0) / n * 100:.0f}%)")
        print(f"   صفقة (دخول أعلى المنطقة، هدف نص المسافة، وقف إغلاق 15د تحت المنطقة): ربح {(g['pnl'] > 0).mean() * 100:.0f}% | متوسط {g['pnl'].mean():+.1f}% | وسيط {g['pnl'].median():+.1f}%")
        print(f"   نفس الصفقة بوقف ثابت (-5% تحت المنطقة): ربح {(g['pnl_hard'] > 0).mean() * 100:.0f}% | متوسط {g['pnl_hard'].mean():+.1f}% | وسيط {g['pnl_hard'].median():+.1f}%")
        g = g.copy(); g["boom"] = (g["outcome"] == "💥").astype(int)
        for col, bins in (("run", [30, 50, 100, 1e9]), ("dn_up_vol", [0, 0.3, 0.6, 1, 1e9]), ("mins_to_touch", [0, 30, 90, 240, 1e9]),
                          ("rvol", [0, 5, 20, 100, 1e9]), ("dollars", [0, 1e6, 5e6, 2e7, 1e12]), ("hour", [0, 9, 12, 16, 24])):
            try:
                gg = g.groupby(pd.cut(g[col], bins), observed=True).agg(n=("boom", "size"), boom=("boom", "mean"), pnl=("pnl", "mean"))
                print(f"   حسب {col}:")
                for idx, rr in gg.iterrows():
                    print(f"      {str(idx):22s} n={int(rr['n']):4d} | انفجار {rr['boom'] * 100:3.0f}% | صفقة {rr['pnl']:+.1f}%")
            except Exception as e:
                print("  ", col, e)


if __name__ == "__main__":
    main()
