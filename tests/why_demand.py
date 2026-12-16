"""تشخيص: أسهم اليوم اللي طارت ورجعت للطلب — أي شرط منعها من التنبيه؟"""
import importlib.util, yfinance as yf, pandas as pd, numpy as np
from datetime import datetime
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
NY = S.NY
uni = S.broad_list(yf); print("universe", len(uni), flush=True)
today = datetime.now(NY).date()
rows = []
for k in range(0, len(uni), 200):
    ch = uni[k:k + 200]
    try:
        dl = yf.download(ch, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    except Exception as e:
        print("dl", e); continue
    for s in ch:
        try:
            d = dl[s].dropna(subset=["Close"])
        except Exception:
            continue
        if d.empty: continue
        et = d.index.tz_convert(NY)
        t = d[et.date == today]; pv = d[(et.date < today) & ((et.hour * 60 + et.minute) < 960)]
        if len(t) < 20 or pv.empty: continue
        pc = float(pv["Close"].iloc[-1])
        if not (0.7 <= pc <= 5): continue
        hi_t = t["High"].idxmax(); hi = float(t["High"].max())
        if hi < pc * 1.15: continue
        before = t[t.index < hi_t]; after = t[t.index > hi_t]
        base = min(pc, float(before["Low"].min()) if len(before) else pc); rng = hi - base
        z_hi, z_lo, stop = hi - 0.382 * rng, hi - 0.618 * rng, hi - 0.786 * rng
        reach = after[(after["Low"] <= z_hi * 1.06)]
        r = dict(sym=s, run=round((hi / pc - 1) * 100), hi_time=hi_t.tz_convert(S.RIYADH).strftime("%H:%M"),
                 now=round(float(t["Close"].iloc[-1]), 2), zone=f"{z_lo:.2f}-{z_hi:.2f}", reached=len(reach) > 0)
        why = []
        if hi < pc * 1.15: why.append("run<15")
        if len(t) < S.DEM_MIN_BARS: why.append(f"bars{len(t)}")
        S.long_base_days(yf, s, 1.0)
        dd = S._cache.get(f"daily_{s}_{today}")
        if (dd is None or dd.empty or hi <= float(dd["High"].iloc[-S.BRK_DAYS:].max())) and hi < pc * 1.4:
            why.append("no5dBreak")
        if len(after) and float(after["Low"].min()) <= stop: why.append("brokeStop")
        if len(reach):
            tt = reach.index[0]
            sub = t[t.index <= tt]
            lok, dol, rv = S.high_liquidity(yf, s, sub, tt.to_pydatetime())
            if not lok: why.append(f"liq({dol/1e3:.0f}k,{rv:.1f}x)")
            if not S.clean_candles(sub[sub.index <= hi_t]): why.append("runNotClean")
            w = sub[sub.index >= sub.index[-1] - pd.Timedelta(minutes=15)]
            if len(w) < 10 or float(((w["High"] - w["Low"]) / w["Close"] < 0.002).mean()) > S.CLEAN_MAX_DASH: why.append("deadNow")
            if (tt - hi_t) < pd.Timedelta(minutes=10): why.append("tooSoon")
        else:
            why.append("notReachedYet")
        r["blocked_by"] = " ".join(why) or "✅ should alert"
        rows.append(r)
df = pd.DataFrame(rows).sort_values("run", ascending=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
print(df.to_string(index=False))
from collections import Counter
c = Counter(w.split("(")[0] for b in df["blocked_by"] for w in b.split() if w)
print("\nأسباب المنع:", c.most_common())
