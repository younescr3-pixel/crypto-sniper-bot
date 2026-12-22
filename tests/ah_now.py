"""الأسهم اللي تتحرك في الأفتر ماركت الحين (تحت 5$)"""
import importlib.util, sys, yfinance as yf, pandas as pd
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
syms = list(S.broad_list(yf)); print("universe", len(syms))
rows = []
for k in range(0, len(syms), 250):
    ch = syms[k:k + 250]
    try:
        d = yf.download(ch, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    except Exception as e:
        print("err", e); continue
    for s in ch:
        try: x = d[s].dropna(subset=["Close"])
        except Exception: continue
        if x.empty: continue
        et = x.index.tz_convert("America/New_York")
        day = sorted(set(et.date))
        tgt = [dd for dd in day if dd.weekday() < 5 and str(dd) <= "2026-12-21"]
        if not tgt: continue
        x = x[et.date == tgt[-1]]; et = x.index.tz_convert("America/New_York"); mm = et.hour * 60 + et.minute
        reg = x[(mm >= 570) & (mm < 960)]; ah = x[mm >= 960]
        if reg.empty or ah.empty: continue
        rc = float(reg["Close"].iloc[-1]); last = float(ah["Close"].iloc[-1]); hi = float(ah["High"].max())
        rows.append((s, rc, last, (last / rc - 1) * 100, (hi / rc - 1) * 100, len(ah)))
df = pd.DataFrame(rows, columns=["sym", "close", "now", "chg", "hi_chg", "bars"]).sort_values("chg", ascending=False)
print(df[df.chg >= 5].head(25).round(3).to_string(index=False))
print("\nZONES")
for _, r in df[(df.hi_chg >= 10) & (df.bars >= 15)].head(15).iterrows():
    pc = r["close"]; hi = pc * (1 + r["hi_chg"] / 100); rng = hi - pc; z38 = hi - .382 * rng; z50 = hi - .5 * rng; z618 = hi - .618 * rng; p = r["now"]
    st = "فوق المنطقة" if p > z38 * 1.01 else ("داخل طرف الذيل" if p >= z50 * .99 else ("بين 50 و61.8" if p >= z618 else "كسر المنطقة"))
    print(f"Z {r['sym']:6} close {pc:.4g} hi {hi:.4g} now {p:.4g} | entry {z38:.4g} cheap {z50:.4g} | {st}")
