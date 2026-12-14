"""
اختبار فكرة: شمعة 4 ساعات تبدأ تطلع ← نحدد منطقة دخول من دعمها/مقاومتها ← ندخل على فريم 3 دقايق
- الأسهم: 0.70$ - 5$ (متوسط حجم > 100 ألف) | آخر سنتين | بيانات Alpaca SIP مع البري/الأفتر
- شموع 4 ساعات بتوقيت نيويورك: 4-8, 8-12, 12-16, 16-20 (مثل TradingView)
- الإشارة (بداية الصعود): داخل شمعة 4 ساعات، أول ساعة فيها:
    السعر كسر قمة الشمعة السابقة + طالع ≥ SIG_UP% عن افتتاح الشمعة + حجم الشمعة لين الحين ≥ VOL_X × المعتاد
- منطقة الدخول = قمة الشمعة السابقة (المقاومة اللي انكسرت تصير دعم)
- الوقف = قاع شمعة الـ4 ساعات لين لحظة الإشارة
- الدخول على 3 دقايق: السعر يرجع يلمس المنطقة ← أول شمعة 3د خضراء تقفل فوق المنطقة = شراء
- الأهداف: هدف1 = قمة الشمعة لحظة الإشارة | هدف2 = أقرب مقاومة 4 ساعات فوق (آخر 30 شمعة) أو +20%
- مقارنة: شراء فوري لحظة الإشارة بنفس الوقف والأهداف
"""
import os, json, time, random, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf
from yfinance import EquityQuery as Q

KEY, SEC = os.environ["ALPACA_KEY"], os.environ["ALPACA_SECRET"]
NY = ZoneInfo("America/New_York")
DAYS = int(os.environ.get("DAYS", "730"))
SIG_UP = float(os.environ.get("SIG_UP", "8"))
VOL_X = float(os.environ.get("VOL_X", "3"))
WAIT_H = 8           # ننتظر الرجوع للمنطقة 8 ساعات تداول كحد أقصى
HOLD_MIN = 2 * 960   # أقصى مدة للصفقة: يومين تداول (دقايق مع البري/الأفتر)
MAX_SIG = 4000
SYMS = [x for x in os.environ.get("SYMS", "").upper().replace(",", " ").split() if x]


def log(*a):
    print(*a, flush=True)


def universe():
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.70, 5]), Q("gt", ["avgdailyvol3m", 100_000])])
    out = []
    for off in range(0, 5000, 250):
        try:
            qs = yf.screen(q, offset=off, size=250, sortField="avgdailyvol3m", sortAsc=False).get("quotes", [])
        except Exception as e:
            log("screen fail", e); break
        out += [x["symbol"] for x in qs if x.get("symbol", "").isalpha()]
        if len(qs) < 250:
            break
    return sorted(set(out))


def bars(symbols, tf, start, end):
    out, token = {}, None
    fmt = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for _ in range(2000):
        q = {"symbols": ",".join(symbols), "timeframe": tf, "start": fmt(start), "end": fmt(end),
             "feed": "sip", "limit": 10000, "adjustment": "split"}
        if token:
            q["page_token"] = token
        req = urllib.request.Request("https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(q),
                                     headers={"APCA-API-KEY-ID": KEY, "APCA-API-SECRET-KEY": SEC})
        js = None
        for k in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    js = json.loads(r.read().decode())
                break
            except Exception as e:
                time.sleep(3 * (k + 1))
        if js is None:
            log("bars fail", symbols[:3]); break
        for s, b in (js.get("bars") or {}).items():
            out.setdefault(s, []).extend(b)
        token = js.get("next_page_token")
        if not token:
            break
        time.sleep(0.25)
    return out


def to_df(b):
    df = pd.DataFrame(b)
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY)
    return df.set_index("t")[["o", "h", "l", "c", "v"]].astype(float)


def signals_for(sym, h1):
    """من شموع الساعة: نبني 4 ساعات ونطلع إشارات بداية الصعود"""
    h1 = h1[(h1.index.hour >= 4) & (h1.index.hour < 20)]
    if len(h1) < 200:
        return []
    key = h1.index.normalize() + pd.to_timedelta(((h1.index.hour - 4) // 4) * 4 + 4, unit="h")
    g = h1.groupby(key)
    h4 = pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last(), "v": g["v"].sum()})
    out = []
    keys = list(h4.index)
    vv = h4["v"].values
    for i in range(21, len(keys)):
        prev = h4.iloc[i - 1]
        avg = float(np.mean(vv[i - 21:i - 1]))
        if avg <= 0:
            continue
        hrs = h1[key == keys[i]]
        cum_v, hi, lo, o4 = 0.0, -1, 1e9, float(hrs["o"].iloc[0])
        for t, r in hrs.iterrows():
            cum_v += r["v"]; hi = max(hi, r["h"]); lo = min(lo, r["l"])
            if (r["c"] > prev["h"] and r["c"] >= o4 * (1 + SIG_UP / 100) and cum_v >= VOL_X * avg
                    and (SYMS or 0.70 <= r["c"] <= 6)):
                zone, stop = float(prev["h"]), float(lo)
                risk = (zone - stop) / zone * 100
                if not (1.5 <= risk <= 25):
                    break
                res_hi = h4["h"].iloc[max(0, i - 30):i]
                above = res_hi[res_hi > hi * 1.02]
                t2 = float(above.min()) if len(above) else hi * 1.2
                out.append(dict(sym=sym, t=t + timedelta(hours=1), zone=zone, stop=stop, t1=float(hi), t2=t2,
                                sig_px=float(r["c"]), risk=risk))
                break
    return out


def simulate(sig, m3):
    """يرجع نتيجة الدخول على 3د (الرجوع للمنطقة) والشراء الفوري"""
    after = m3[m3.index >= sig["t"]]
    res = {}
    # شراء فوري
    res["now"] = walk(after, sig["sig_px"], sig)
    # انتظار الرجوع للمنطقة + شمعة 3د خضراء تقفل فوقها
    win = after[after.index < sig["t"] + timedelta(hours=WAIT_H)]
    touched, entry_i = False, None
    for k in range(len(win)):
        r = win.iloc[k]
        if r["l"] <= sig["stop"]:
            break
        if r["l"] <= sig["zone"] * 1.01:
            touched = True
        if touched and r["c"] > r["o"] and r["c"] > sig["zone"]:
            entry_i = k; break
    if entry_i is None:
        res["zone"] = None
        res["missed_run"] = float(win["h"].max() / sig["zone"] - 1) * 100 if len(win) else 0
        return res
    e_t = win.index[entry_i]
    res["zone"] = walk(after[after.index > e_t], float(win["c"].iloc[entry_i]), sig)
    return res


def walk(df, entry, sig):
    """نمشي على الشموع: هدف1 / هدف2 / وقف / نهاية المدة"""
    df = df.iloc[:HOLD_MIN // 3]
    out = {"entry": entry}
    for name, tgt in (("t1", sig["t1"]), ("t2", sig["t2"])):
        if tgt <= entry * 1.005:
            tgt = entry * 1.1
        ret = None
        for _, r in df.iterrows():
            if r["l"] <= sig["stop"]:
                ret = (sig["stop"] / entry - 1) * 100; break
            if r["h"] >= tgt:
                ret = (tgt / entry - 1) * 100; break
        if ret is None:
            ret = (float(df["c"].iloc[-1]) / entry - 1) * 100 if len(df) else 0
        out[name] = ret
    out["mfe"] = (float(df["h"].max()) / entry - 1) * 100 if len(df) else 0
    return out


def main():
    end = datetime.now(timezone.utc) - timedelta(minutes=30)
    start = end - timedelta(days=DAYS)
    uni = SYMS or universe()
    log(f"الأسهم: {len(uni)} | من {start.date()} | إشارة: كسر قمة السابقة + {SIG_UP}% + حجم {VOL_X}×")
    sigs = []
    for k in range(0, len(uni), 50):
        chunk = uni[k:k + 50]
        b = bars(chunk, "1Hour", start, end)
        for s, bb in b.items():
            try:
                sigs += signals_for(s, to_df(bb))
            except Exception as e:
                log("sig err", s, e)
        log(f"  {k + len(chunk)}/{len(uni)} | إشارات: {len(sigs)}")
    if len(sigs) > MAX_SIG:
        random.seed(1); sigs = random.sample(sigs, MAX_SIG)
    log(f"نختبر {len(sigs)} إشارة على 3 دقايق")
    by_day = {}
    for s in sigs:
        by_day.setdefault(s["t"].date(), []).append(s)
    rows = []
    for n, (d, ss) in enumerate(sorted(by_day.items())):
        syms = sorted({s["sym"] for s in ss})
        t0 = min(s["t"] for s in ss) - timedelta(hours=1)
        mb = bars(syms, "1Min", t0, min(t0 + timedelta(days=4), end))
        for s in ss:
            if s["sym"] not in mb:
                continue
            m1 = to_df(mb[s["sym"]])
            m3 = m1.resample("3min", label="left").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna()
            r = simulate(s, m3)
            row = dict(sym=s["sym"], t=str(s["t"]), zone=s["zone"], stop=s["stop"], risk=s["risk"],
                       t1=s["t1"], t2=s["t2"], sig_px=s["sig_px"])
            for k2 in ("now", "zone"):
                v = r.get(k2)
                for f in ("entry", "t1", "t2", "mfe"):
                    row[f"{k2}_{f}"] = v.get(f) if v else None
            row["missed_run"] = r.get("missed_run")
            rows.append(row)
        if n % 50 == 0:
            log(f"  يوم {n}/{len(by_day)} | صفقات {len(rows)}")
    df = pd.DataFrame(rows)
    df.to_csv("h4_trades.csv", index=False)
    if SYMS:
        pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
        log(df[["sym", "t", "sig_px", "zone", "stop", "t1", "t2", "now_t1", "zone_entry", "zone_t1", "zone_t2", "zone_mfe", "missed_run"]].round(3).to_string())
    report(df)


def report(df):
    log("\n================ النتايج ================")
    log(f"إشارات: {len(df)} | متوسط المخاطرة (المنطقة→الوقف): {df['risk'].median():.1f}%")
    z = df[df["zone_entry"].notna()]
    log(f"رجع للمنطقة وأعطى دخول 3د: {len(z)} ({len(z) / len(df) * 100:.0f}%) | ما رجع: {len(df) - len(z)}"
        f" (طار بدونك: وسيط {df.loc[df['zone_entry'].isna(), 'missed_run'].median():.1f}%)")
    for name, col in (("شراء فوري", "now"), ("دخول المنطقة على 3د", "zone")):
        d = df[df[f"{col}_entry"].notna()]
        for t in ("t1", "t2"):
            x = d[f"{col}_{t}"].astype(float)
            log(f"  {name} | هدف {t[-1]}: صفقات {len(x)} | ربح {(x > 0).mean() * 100:.0f}% | متوسط {x.mean():+.2f}%"
                f" | وسيط {x.median():+.2f}% | مجموع {x.sum():+.0f}%")
        log(f"  {name} | أعلى صعود بعد الدخول (وسيط): {d[f'{col}_mfe'].median():.1f}%")
    df["year"] = df["t"].str[:4]
    for y, d in df.groupby("year"):
        d = d[d["zone_entry"].notna()]
        if len(d):
            log(f"  {y}: دخول المنطقة هدف1 متوسط {d['zone_t1'].mean():+.2f}% | ربح {(d['zone_t1'] > 0).mean() * 100:.0f}% | {len(d)} صفقة")


if __name__ == "__main__":
    main()
