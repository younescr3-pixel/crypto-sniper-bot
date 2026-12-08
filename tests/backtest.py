import sys
import pandas as pd, numpy as np
import yfinance as yf
from zoneinfo import ZoneInfo
RIY = ZoneInfo("Asia/Riyadh")
BAR = 3; VOL_X = 2.0; STOP_ATR = 2.0; RSI_MAX = 92; SQ_BARS = 30; MAX_EXT = 3.0
BASE_N = 30; MOVE_VOLX = 3.0; MAX_W = 25.0
def rma(x, n): return x.ewm(alpha=1 / n, adjust=False).mean()
def atr(d, n):
    pc = d["Close"].shift()
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - pc).abs(), (d["Low"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = d["High"].iloc[0] - d["Low"].iloc[0]
    return rma(tr, n)
def rsi(c, n=14):
    ch = c.diff(); up, dn = rma(ch.clip(lower=0), n), rma((-ch).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, 1e-12))
def bars_since(cond):
    out, last = [], None
    for i, v in enumerate(cond.values):
        if v: last = i
        out.append(i - last if last is not None else 999)
    return pd.Series(out, index=cond.index)
def agg(x): return x.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
def t(ts): return ts.tz_convert(RIY).strftime("%m-%d %H:%M")
def run(sym):
    d1 = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
    if isinstance(d1.columns, pd.MultiIndex): d1.columns = d1.columns.get_level_values(0)
    d1 = d1.dropna(subset=["Close"]); d1.index = d1.index.tz_convert("UTC")
    d = d1.resample(f"{BAR}min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    print(f"\n===== {sym}: {len(d1)} شمعة دقيقة، {len(d)} شمعة 3د، من {t(d.index[0])} إلى {t(d.index[-1])} (الرياض)")
    o, h, l, c, v = d["Open"], d["High"], d["Low"], d["Close"], d["Volume"].fillna(0)
    a = atr(d, 14); e9 = c.ewm(span=9, adjust=False).mean(); e20 = c.ewm(span=20, adjust=False).mean()
    e50 = c.ewm(span=50, adjust=False).mean(); r = rsi(c); va = v.rolling(20).mean()
    rg = (h - l).clip(lower=1e-4); bw = 2 * c.rolling(20).std(ddof=0); sqb = bars_since(bw < 1.5 * atr(d, 20))
    hh = h.rolling(20).max().shift(); pa = a.shift().fillna(0); pe20 = e20.shift().fillna(0)
    en = ((c > hh) & (v > va * VOL_X) & (rg > pa * 1.3) & ((c - l) / rg >= 0.7) & (c > e50) & (e20 > e50)
          & ((o - pe20) <= MAX_EXT * pa) & (r > 55) & (r < RSI_MAX) & (sqb <= SQ_BARS)).fillna(False)
    uw = h - pd.concat([o, c], axis=1).max(axis=1)
    ds = (((uw >= rg / 2) & (v > va * 1.5)).astype(int) + ((c < o) & (v > va * VOL_X)).astype(int)
          + ((r.shift() > 75) & (r < r.shift())).astype(int) + (c < e9).astype(int))
    p = False; tr = ep = rk = None; hit = 0; last_move = None; events = 0
    for i in range(60, len(d)):
        ts = d.index[i]
        # 🚀: الشمعة وهي تتكوّن (نعيدها دقيقة بدقيقة)
        base = d.iloc[i - BASE_N:i]
        b_hi, b_lo = float(base["High"].max()), float(base["Low"].min())
        width = (b_hi / b_lo - 1) * 100 if b_lo > 0 else 999
        avgv = float(v.iloc[i - 20:i].mean())
        if (last_move is None or (ts - last_move).total_seconds() > 3600) and width <= MAX_W and avgv > 0:
            sub = d1[(d1.index >= ts) & (d1.index < ts + pd.Timedelta(minutes=BAR))]
            for k in range(1, len(sub) + 1):
                part = sub.iloc[:k]
                po, ph, pl, pc_ = float(part["Open"].iloc[0]), float(part["High"].max()), float(part["Low"].min()), float(part["Close"].iloc[-1])
                prg = max(ph - pl, 1e-4); pv = float(part["Volume"].sum()) * BAR / k
                if (pc_ > b_hi and pv >= avgv * MOVE_VOLX and prg > float(pa.iloc[i]) * 1.3
                        and (pc_ - pl) / prg >= 0.7 and pc_ > po and pc_ < 5):
                    stop = b_lo * 0.99; risk = pc_ - stop
                    fut = d1[(d1.index > part.index[-1]) & (d1.index <= part.index[-1] + pd.Timedelta(hours=3))]
                    mx = float(fut["High"].max()) if len(fut) else pc_
                    mn = float(fut["Low"].min()) if len(fut) else pc_
                    print(f"🚀 دخول  {t(part.index[-1] + pd.Timedelta(minutes=1))}  سعر {pc_:.3f}  | قمة التجميع {b_hi:.3f} قاع {b_lo:.3f} ({width:.0f}%)"
                          f"  حجم {pv / avgv:.1f}×  | وقف {stop:.3f} ({(stop / pc_ - 1) * 100:.1f}%)"
                          f"  | بعدها خلال 3 ساعات: أعلى {mx:.3f} ({(mx / pc_ - 1) * 100:+.0f}%) أقل {mn:.3f} ({(mn / pc_ - 1) * 100:+.0f}%)")
                    last_move = ts; events += 1
                    break
        # 🟡: إشارة المؤشر على الشمعة المسكّرة
        if p:
            if h.iloc[i] >= ep + 2 * rk: hit = 2
            elif h.iloc[i] >= ep + rk and hit < 1: hit = 1
            if hit > 0: tr = max(tr, ep)
            if c.iloc[i] < tr or c.iloc[i] < e20.iloc[i] or ds.iloc[i] >= 2: p = False
            else: tr = max(tr, h.iloc[i] - a.iloc[i] * STOP_ATR)
        elif en.iloc[i]:
            p, hit = True, 0; ep, rk = float(c.iloc[i]), float(a.iloc[i]) * STOP_ATR; tr = ep - rk
            if c.iloc[i] < 5:
                print(f"🟡 تنبيه {t(ts + pd.Timedelta(minutes=BAR))}  سعر {ep:.3f}  | التجميع {b_lo:.3f} - {b_hi:.3f}")
                events += 1
    if not events:
        print("ما طلع أي تنبيه")
for s in sys.argv[1:]:
    try: run(s)
    except Exception as e: print(s, "خطأ:", e)
