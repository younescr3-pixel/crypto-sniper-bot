import os, sys
os.environ["DRY"] = "1"
src = open("tests/saudi_bot.py").read().replace('if __name__ == "__main__":\n    main()', '')
exec(src)
syms, names = universe()
dl = yf.download(syms, period="1d", interval="1m", group_by="ticker", progress=False, threads=True, auto_adjust=False)
rows = []
for s in syms:
    try: d = dl[s].dropna(subset=["Close"])
    except Exception: continue
    if len(d) < 30: continue
    hi_t = d["High"].idxmax(); hi = float(d["High"].max()); before = d[d.index < hi_t]
    if not len(before): continue
    base = float(before["Low"].min()); run = (hi / base - 1) * 100
    turn = float((d["Close"] * d["Volume"]).sum()) / 1e6; p = float(d["Close"].iloc[-1]); rng = hi - base
    rows.append((run, s, names[s][:18], base, hi, p, (hi - p) / rng * 100 if rng else 0, turn, str(hi_t)[11:16]))
for r in sorted(rows, reverse=True)[:15]:
    print(f"{r[1]:8} {r[2]:18} طلعة {r[0]:4.1f}% | {r[3]:.2f}→{r[4]:.2f} قمة {r[8]} | الحين {r[5]:.2f} تصحيح {r[6]:.0f}% | سيولة {r[7]:.0f}م")
