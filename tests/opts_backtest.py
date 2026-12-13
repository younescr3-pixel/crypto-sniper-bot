"""
اختبار على الماضي: هل الكول غير الطبيعي يسبق طلوع السهم؟
- الأسهم: 5$ إلى 10$ عليها أوبشن، آخر 6 شهور
- الإشارة: حجم كول قريب الانتهاء وفوق السعر ≥ 5× معدله (20 يوم) + 100 ألف $ + الكول أكثر من البوت بمرتين
- النتيجة: وش صار للسهم بعد يوم / 3 / 5 أيام مقارنة بالأيام العادية
"""
import os, json, time, urllib.request, urllib.parse
from collections import defaultdict
from datetime import date, timedelta
import numpy as np
import pandas as pd
import yfinance as yf

H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
START, END = date(2026, 6, 1), date(2026, 12, 12)
VOL_X, MIN_PREM, CP_RATIO, MAX_DTE = 5.0, 100_000, 2.0, 30


def get(base, path, **q):
    url = base + path + "?" + urllib.parse.urlencode(q)
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (k + 1)); continue
            print("HTTP", e.code, path, e.read().decode()[:120]); return None
        except Exception as e:
            time.sleep(2 * (k + 1))
    return None


def universe():
    from yfinance import EquityQuery as Q
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 5, 10]), Q("gt", ["avgdailyvol3m", 500_000])])
    out = []
    for off in (0, 250, 500):
        try:
            res = yf.screen(q, offset=off, size=250, sortField="avgdailyvol3m", sortAsc=False)
        except Exception as e:
            print("screen fail", e); break
        qs = res.get("quotes", [])
        out += [x["symbol"] for x in qs if x.get("symbol", "").isalpha()]
        if len(qs) < 250:
            break
    return out


def contracts(unds):
    rows = []
    for status in ("inactive", "active"):
        tok = None
        for _ in range(50):
            q = dict(underlying_symbols=",".join(unds), status=status, limit=10000,
                     expiration_date_gte=str(START), expiration_date_lte=str(END + timedelta(days=MAX_DTE + 5)))
            if tok:
                q["page_token"] = tok
            js = get("https://paper-api.alpaca.markets", "/v2/options/contracts", **q)
            if not js:
                break
            rows += js.get("option_contracts", [])
            tok = js.get("next_page_token")
            if not tok:
                break
    return rows


def opt_bars(syms):
    out = {}
    for k in range(0, len(syms), 100):
        tok = None
        for _ in range(50):
            q = dict(symbols=",".join(syms[k:k + 100]), timeframe="1Day", start=str(START), end=str(END), limit=10000)
            if tok:
                q["page_token"] = tok
            js = get("https://data.alpaca.markets", "/v1beta1/options/bars", **q)
            if not js:
                break
            for s, bs in (js.get("bars") or {}).items():
                out.setdefault(s, []).extend(bs)
            tok = js.get("next_page_token")
            if not tok:
                break
        time.sleep(0.25)
    return out


def main():
    t0 = time.time()
    unds = universe()
    print("stocks $5-10:", len(unds))
    px = yf.download(unds, start=str(START - timedelta(days=40)), end=str(END + timedelta(days=10)), interval="1d",
                     group_by="ticker", auto_adjust=False, progress=False, threads=True)
    events, normal = [], []
    for k in range(0, len(unds), 20):
        batch = unds[k:k + 20]
        cs = contracts(batch)
        if not cs:
            continue
        by_und = defaultdict(list)
        for c in cs:
            by_und[c["underlying_symbol"]].append(c)
        bars = opt_bars([c["symbol"] for c in cs])
        meta = {c["symbol"]: c for c in cs}
        for u in batch:
            try:
                d = (px[u] if isinstance(px.columns, pd.MultiIndex) else px).dropna()
            except Exception:
                continue
            if len(d) < 60 or u not in by_und:
                continue
            close = {ix.date(): float(v) for ix, v in d["Close"].items()}
            days = sorted(close)
            # كول/بوت قريب وفوق السعر: حجم وقيمة لكل يوم
            cv, cp, pp = defaultdict(float), defaultdict(float), defaultdict(float)
            for c in by_und[u]:
                for b in bars.get(c["symbol"], []):
                    dd = date.fromisoformat(b["t"][:10])
                    if dd not in close:
                        continue
                    exp = date.fromisoformat(c["expiration_date"])
                    dte = (exp - dd).days
                    if dte < 0 or dte > MAX_DTE:
                        continue
                    strike = float(c["strike_price"])
                    prem = float(b["v"]) * float(b.get("vw") or b["c"]) * 100
                    if c["type"] == "call" and strike > close[dd]:
                        cv[dd] += float(b["v"]); cp[dd] += prem
                    elif c["type"] == "put" and strike < close[dd]:
                        pp[dd] += prem
            ser = pd.Series({dd: cv.get(dd, 0.0) for dd in days})
            avg = ser.shift(1).rolling(20).mean()
            for i, dd in enumerate(days):
                if dd < START + timedelta(days=32) or i + 5 >= len(days) or not np.isfinite(avg.iloc[i]) or avg.iloc[i] <= 0:
                    continue
                c0 = close[dd]
                r1 = close[days[i + 1]] / c0 - 1
                r3 = close[days[i + 3]] / c0 - 1
                r5 = close[days[i + 5]] / c0 - 1
                hi5 = float(d["High"][[ix.date() in days[i + 1:i + 6] for ix in d.index]].max()) / c0 - 1
                row = dict(sym=u, day=str(dd), r1=r1 * 100, r3=r3 * 100, r5=r5 * 100, hi5=hi5 * 100,
                           volx=ser.iloc[i] / avg.iloc[i], prem=cp.get(dd, 0), cpr=cp.get(dd, 0) / max(pp.get(dd, 0), 1))
                if row["volx"] >= VOL_X and row["prem"] >= MIN_PREM and row["cpr"] >= CP_RATIO:
                    events.append(row)
                else:
                    normal.append(row)
        print(f"batch {k // 20 + 1}: signals {len(events)} | normal days {len(normal)} | {time.time() - t0:.0f}s")
    E, N = pd.DataFrame(events), pd.DataFrame(normal)
    print(f"\nSIGNALS: {len(E)} in {E.sym.nunique() if len(E) else 0} stocks | NORMAL DAYS: {len(N)}")
    if not len(E):
        return
    for k in ("r1", "r3", "r5", "hi5"):
        print(f"{k:4s} signal mean {E[k].mean():+6.2f}% median {E[k].median():+6.2f}% up {np.mean(E[k] > 0) * 100:4.0f}% "
              f"| normal mean {N[k].mean():+6.2f}% median {N[k].median():+6.2f}% up {np.mean(N[k] > 0) * 100:4.0f}%")
    print(f"hit +5% high within 5 days: signal {np.mean(E.hi5 >= 5) * 100:.0f}% | normal {np.mean(N.hi5 >= 5) * 100:.0f}%")
    print(f"hit +10% high within 5 days: signal {np.mean(E.hi5 >= 10) * 100:.0f}% | normal {np.mean(N.hi5 >= 10) * 100:.0f}%")
    print(f"fell -5%+ in 5 days (close): signal {np.mean(E.r5 <= -5) * 100:.0f}% | normal {np.mean(N.r5 <= -5) * 100:.0f}%")
    # أقوى الإشارات (حجم 10× فأكثر)
    S = E[E.volx >= 10]
    if len(S):
        print(f"\nSTRONG (volx>=10): {len(S)} | r1 mean {S.r1.mean():+.2f}% | r5 mean {S.r5.mean():+.2f}% | up5 {np.mean(S.r5 > 0) * 100:.0f}% | hit+10% {np.mean(S.hi5 >= 10) * 100:.0f}%")
    print("\nTOP 20 SIGNALS BY PREMIUM:")
    print(E.sort_values("prem", ascending=False).head(20)[["sym", "day", "volx", "prem", "cpr", "r1", "r5", "hi5"]].round(1).to_string(index=False))
    print(f"\ndone in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
