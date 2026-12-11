"""الحين: أسهم تحت 10$ دخلتها سيولة قوية اليوم (حجم اليوم ÷ المعتاد)"""
import yfinance as yf
from yfinance import EquityQuery as Q
base = [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", 0.5, 10]), Q("gt", ["dayvolume", 300_000])]
seen = {}
for sort in ("dayvolume", "percentchange"):
    for off in (0, 250):
        try:
            res = yf.screen(Q("and", base), offset=off, size=250, sortField=sort, sortAsc=False)
        except Exception as e:
            print("screen fail", sort, e); continue
        for x in res.get("quotes", []):
            seen[x["symbol"]] = x
rows = []
for s, x in seen.items():
    v, av, p = x.get("regularMarketVolume") or 0, x.get("averageDailyVolume3Month") or 0, x.get("regularMarketPrice") or 0
    if not av or not p:
        continue
    rv = v / av
    dol = v * p
    if rv >= 3 and dol >= 2_000_000:
        rows.append((rv, s, p, x.get("regularMarketChangePercent") or 0, dol, x.get("sharesOutstanding") or 0,
                     x.get("regularMarketDayHigh") or 0, x.get("regularMarketDayLow") or 0, x.get("shortName", "")[:28]))
rows.sort(reverse=True)
print(f"checked {len(seen)} | strong liquidity: {len(rows)}")
for rv, s, p, ch, dol, sh, hi, lo, nm in rows[:25]:
    pos = (p - lo) / (hi - lo) * 100 if hi > lo else 0
    print(f"{s:6s} {p:7.3f} {ch:+7.1f}%  RVOL {rv:6.1f}x  ${dol/1e6:6.1f}M  shares {sh/1e6:7.1f}M  range-pos {pos:3.0f}%  {nm}")
