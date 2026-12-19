import os, sys, time
os.environ["DRY"] = "1"
src = open("tests/crypto_bot.py").read().replace('if __name__ == "__main__":\n    main()', '')
exec(src)
tk = tickers()
c = sorted([x for x in tk if (x[3] / x[4] - 1) * 100 >= 10], key=lambda x: -x[5])
print("عملات بسيولة 1م$+:", len(tk), "| مدى 24س 10%+:", len(c))
for inst, base, last, hi24, lo24, vol in c[:30]:
    rows = candles(inst)
    his = [r[2] for r in rows]; i = max(range(len(rows)), key=lambda k: his[k]); hi = his[i]
    bot = min(r[3] for r in rows[:i]) if i > 0 else rows[0][3]; rng = hi - bot
    run = (hi / bot - 1) * 100 if bot else 0
    p = rows[-1][4]; z38 = hi - .382 * rng; z618 = hi - .618 * rng
    ago = len(rows) - i
    st = ("طلعة<15%" if run < 15 else "القمة توها" if ago < 10 else "انكسرت" if min(r[3] for r in rows[i+1:] or [rows[-1]]) < z618 * .97
          else "فوق المنطقة بعيد" if p > z38 * 1.12 else "يقرّب (ينتظر 3 شموع حمر)" if p > z38 else "داخل المنطقة")
    print(f"{base:8s} 24س {(hi24/lo24-1)*100:5.0f}% | طلعة 5س {run:5.0f}% قبل {ago:3d}د | السعر {fp(p)} منطقة {fp(hi-.5*rng)}-{fp(z38)} | {st} | سيولة {vol/1e6:.1f}م")
