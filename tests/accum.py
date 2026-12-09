"""🧲 قائمة يومية: أسهم تحت 5$ عليها بصمة مضارب يجمع (من الشارت اليومي)"""
import sys, re, yaml, importlib.util, time
import pandas as pd
import yfinance as yf

# نستخرج كود البوت من bot.yml عشان نستخدم نفس قائمة الأسهم وطريقة الإرسال
wf = yaml.safe_load(open(".github/workflows/bot.yml"))
for job in wf["jobs"].values():
    for st in job["steps"]:
        r = st.get("run", "")
        if "PYEOF" in r:
            open("scanner.py", "w").write(r.split("PYEOF' > scanner.py\n")[1].split("PYEOF")[0])
spec = importlib.util.spec_from_file_location("scanner", "scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)

TEST = "--test" in sys.argv
LOOK_DAYS = 10        # نفحص آخر 10 أيام
ACC_VOL_X = 2.0       # حجم اليوم ≥ ضعفين المعتاد
ACC_MAX_MOVE = 5.0    # والسعر تحرك أقل من 5%
ACC_MIN_DAYS = 2      # يتكرر يومين على الأقل
BASE_DAYS = 20        # تجميع آخر 20 يوم
BASE_MAX = 30.0       # عرض التجميع ≤ 30%
MIN_DOLLARS = 100_000

syms = S.broad_list(yf)
print("stocks:", len(syms))
picks = []
for i in range(0, len(syms), 200):
    chunk = syms[i:i + 200]
    try:
        data = yf.download(chunk, period="4mo", interval="1d", group_by="ticker", auto_adjust=False,
                           progress=False, threads=True)
    except Exception as e:
        print("dl fail", e); continue
    for sym in chunk:
        try:
            d = (data[sym] if isinstance(data.columns, pd.MultiIndex) else data).dropna()
        except Exception:
            continue
        if len(d) < 60:
            continue
        c = float(d["Close"].iloc[-1])
        if not (S.MIN_PRICE <= c < S.MAX_PRICE):
            continue
        avg = d["Volume"].iloc[:-LOOK_DAYS].tail(50).mean()
        if avg <= 0:
            continue
        rec = d.tail(LOOK_DAYS)
        prev = d["Close"].shift(1).tail(LOOK_DAYS)
        rg = (rec["High"] - rec["Low"]).replace(0, 1e-9)
        move = (rec["Close"] / prev - 1).abs() * 100
        pos = (rec["Close"] - rec["Low"]) / rg
        acc = (rec["Volume"] >= avg * ACC_VOL_X) & (move <= ACC_MAX_MOVE) & (pos >= 0.5) & \
              (rec["Volume"] * rec["Close"] >= MIN_DOLLARS)
        n = int(acc.sum())
        if n < ACC_MIN_DAYS:
            continue
        base = d.tail(BASE_DAYS)
        b_hi, b_lo = float(base["High"].max()), float(base["Low"].min())
        width = (b_hi / b_lo - 1) * 100
        drop = (1 - c / float(d["High"].tail(LOOK_DAYS).max())) * 100
        if width > BASE_MAX or drop > 15:
            continue
        lows = base["Low"].values
        rising = lows[-5:].min() >= lows[:10].min()
        volx = float((rec["Volume"][acc] / avg).mean())
        picks.append(dict(sym=sym, n=n, volx=volx, c=c, lo=b_lo, hi=b_hi, w=width, rising=rising,
                          last=rec.index[acc.values][-1].strftime("%m/%d")))
    time.sleep(1)

picks.sort(key=lambda x: (x["n"], x["rising"], x["volx"]), reverse=True)
top = picks[:10]
print(len(picks), "found")
lines = []
for k, p in enumerate(top, 1):
    lines.append(f"{k}. {p['sym']} — {S.fp(p['c'])}\n"
                 f"   🧲 {p['n']} أيام تجميع (حجم {p['volx']:.1f}× والسعر ثابت) — آخرها {p['last']}\n"
                 f"   📦 الصندوق {S.fp(p['lo'])} – {S.fp(p['hi'])} ({p['w']:.0f}%)"
                 + (" | 📈 قيعان ترتفع" if p["rising"] else ""))
    print(lines[-1])
msg = ("\n\n".join(lines) if lines else "ما فيه أسهم عليها بصمة تجميع اليوم") + \
      "\n\n👀 البوت بيراقبها، ولما تخترق الصندوق يجيك 🚀"
title = ("🧪 تجريبي — " if TEST else "") + f"🧲 أسهم يجمع فيها مضارب ({len(top)})"
S.send(title, msg, priority=4, tags=["magnet"])
