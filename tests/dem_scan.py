"""تشخيص: كل سهم طار 20%+ اليوم — وين هو من منطقة الطلب"""
import importlib.util, yfinance as yf, pandas as pd
from datetime import datetime
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
uni = S.broad_list(yf); print("universe", len(uni), flush=True)
today = datetime.now(S.NY).date(); rows = []
for k in range(0, len(uni), 150):
    ch = uni[k:k + 150]
    try:
        data = yf.download(ch, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True)
    except Exception as e:
        print("dl", e); continue
    for s in ch:
        try:
            d = data[s].dropna(subset=["Close"])
        except Exception:
            continue
        if d.empty: continue
        et = d.index.tz_convert(S.NY)
        t = d[et.date == today]; pv = d[(et.date < today) & ((et.hour * 60 + et.minute) < 960)]
        if len(t) < 5 or pv.empty: continue
        pc = float(pv["Close"].iloc[-1]); hi = float(t["High"].max()); p = float(t["Close"].iloc[-1])
        if not (0.7 <= pc <= 5) or hi < pc * 1.2: continue
        ht = t["High"].idxmax(); b = t[t.index < ht]; a = t[t.index > ht]
        base = min(pc, float(b["Low"].min()) if len(b) else pc); rng = hi - base
        retr = (hi - p) / rng * 100; deep = (hi - float(a["Low"].min())) / rng * 100 if len(a) else 0
        rows.append(dict(sym=s, pc=round(pc, 2), hi=round(hi, 2), run=round((hi / pc - 1) * 100), now=round(p, 2),
                         retr_now=round(retr), max_retr=round(deep), hi_time=str(ht.tz_convert(S.RIYADH).strftime("%H:%M")),
                         bars=len(t)))
df = pd.DataFrame(rows).sort_values("run", ascending=False)
pd.set_option("display.width", 200); print(df.to_string(index=False))
