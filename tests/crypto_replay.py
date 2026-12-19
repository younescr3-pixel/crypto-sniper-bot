"""إعادة تشغيل تجربة الكريبتو على آخر 10 ساعات دقيقة بدقيقة: القواعد الحالية vs المطوّرة"""
import os, json, time, urllib.request
os.environ["DRY"] = "1"
exec(open("tests/crypto_bot.py").read().replace('if __name__ == "__main__":\n    main()', ''))
def hist(inst):
    a = get(f"https://www.okx.com/api/v5/market/candles?instId={inst}&bar=1m&limit=300")["data"]
    b = get(f"https://www.okx.com/api/v5/market/candles?instId={inst}&bar=1m&limit=300&after={a[-1][0]}")["data"]
    rows = [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7])) for r in a + b]
    return sorted(set(rows))
def signal(rows, V, seen):
    his = [r[2] for r in rows]; hi_i = max(range(len(rows)), key=lambda i: his[i]); hi = his[hi_i]
    if hi_i < 5 or len(rows) - hi_i < 10: return None
    bot = min(r[3] for r in rows[:hi_i]); rng = hi - bot
    if rng <= 0 or (hi / bot - 1) * 100 < MIN_RUN: return None
    z38, z50, z618 = hi - .382 * rng, hi - .5 * rng, hi - .618 * rng
    if V == "old": stop, tg = z618 * .97, (hi - .236 * rng, hi, hi + .272 * rng)
    else: stop, tg = z618 * .995, (hi, hi + .272 * rng, hi + .618 * rng)
    after = rows[hi_i + 1:]
    if min(r[3] for r in after) < stop: return None
    p = rows[-1][4]; rk = f"{hi}"; now_ms = rows[-1][0]
    b3 = [b for b in bars3(rows[hi_i:]) if b[0] + 180000 <= now_ms + 60000]
    if len(b3) >= 3 and rk + "r" not in seen and z38 < p <= z38 * 1.12:
        k = 0
        while k < min(3, len(b3)) and b3[-1 - k][4] < b3[-1 - k][1]: k += 1
        drop = (b3[-1][4] / b3[-k][1] - 1) * 100 if k else 0
        ok = (k >= 3 or (k >= 1 and drop <= -4)) if V == "old" else (k >= 1 and drop <= -1.5)
        if ok:
            seen.add(rk + "r"); return ("🔻", [z38, z50], stop, tg)
    if b3:
        t, o, h, l, c, v = b3[-1]; rg = h - l; lower = min(o, c) - l
        if rg > 0 and rg / c * 100 >= 1.5 and stop < l <= z38 * 1.01 and lower >= .5 * rg and c >= l + .6 * rg and c >= z618 \
                and (rk, t) not in seen and now_ms - t < 5 * 60000 and sum(1 for x in seen if isinstance(x, tuple) and x[0] == rk) < 2:
            seen.add((rk, t)); return ("✅", [c], l * .99 if V == "old" else max(l * .99, stop), tg)
    return None
def outcome(fut, orders, stop, tg):
    filled = []; sold = 0.0; pnl = 0.0; cur_stop = stop; hit = 0
    for ts, o, h, l, c, v in fut:
        for px in orders:
            if px not in filled and l <= px: filled.append(px)
        if not filled: continue
        avg = sum(filled) / len(filled)
        if l <= cur_stop:
            pnl += (1 - sold) * (cur_stop / avg - 1); return "وقف" if hit == 0 else f"هدف{hit}+وقف تعادل", pnl * 100, len(filled)
        while hit < 3 and h >= tg[hit]:
            pnl += (1 / 3) * (tg[hit] / avg - 1); sold += 1 / 3; hit += 1; cur_stop = max(cur_stop, avg)
        if hit == 3: return "هدف3", pnl * 100, len(filled)
    if not filled: return "ما تنفذ", 0.0, 0
    avg = sum(filled) / len(filled)
    pnl += (1 - sold) * (fut[-1][4] / avg - 1)
    return (f"هدف{hit}" if hit else "مفتوح"), pnl * 100, len(filled)
tk = tickers(); res = {"old": [], "new": []}
for inst, base, *_ in sorted(tk, key=lambda x: -x[5])[:100]:
    try: rows = hist(inst)
    except Exception as e: print(inst, e); continue
    time.sleep(0.1)
    if len(rows) < 400: continue
    for V in ("old", "new"):
        seen = set()
        for t in range(300, len(rows) - 5):
            s = signal(rows[t - 300:t], V, seen)
            if s:
                kind, orders, stop, tg = s
                r, pnl, nf = outcome(rows[t:], orders, stop, tg)
                res[V].append(dict(sym=base, kind=kind, res=r, pnl=pnl, nf=nf, rr=(tg[0] / (sum(orders) / len(orders)) - 1) / max(1e-9, 1 - stop / (sum(orders) / len(orders)))))
import pandas as pd
for V in ("old", "new"):
    df = pd.DataFrame(res[V])
    print(f"\n===== {'القواعد الحالية' if V == 'old' else 'المطوّرة'} — آخر ~10 ساعات =====")
    if df.empty: print("لا تنبيهات"); continue
    for k, g in df.groupby("kind"):
        f = g[g.nf > 0]
        print(f"{k}: تنبيهات {len(g)} | تنفذ {len(f)} | نتائج {dict(f.res.value_counts())} | متوسط الصفقة {f.pnl.mean():+.2f}% | مجموع {f.pnl.sum():+.1f}% | ربح:خسارة الهدف1/الوقف {g.rr.median():.2f}")
    print(df.round(2).to_string(index=False))
