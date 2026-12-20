"""🇸🇦 السوق السعودي: نفس طريقة منطقة الطلب وطرف الذيل (بيانات ياهو متأخرة ~15 دقيقة)
🔻 حط أوامرك — ✅ ارتد بذيل | الوقف تحت 61.8% بشوي (أقرب — من تجربة الكريبتو)"""
import json, time, os, urllib.request, datetime as dt
import yfinance as yf, pandas as pd
from yfinance import EquityQuery
NTFY = "YOUNES17"; STATE = "saudi_state.json"
RIYADH = dt.timezone(dt.timedelta(hours=3))
MIN_RUN = 4.0          # السوق السعودي حده اليومي 10% ← طلعة 4%+ من قاع اليوم
MIN_TURN = 3_000_000   # سيولة اليوم 3 مليون ريال+
DAY_CAP = 30
DRY = os.environ.get("DRY") == "1"
def now(): return dt.datetime.now(RIYADH)
def log(m): print(now().strftime("%H:%M:%S"), m, flush=True)
def fp(x): return f"{x:.2f}"
def send(title, body, click):
    print("ALERTBODY " + title + " ¦ " + body.replace("\n", " ¦ "), flush=True)
    if DRY: return
    payload = {"topic": NTFY, "title": title, "message": body, "priority": 4, "tags": ["saudi_arabia"], "click": click}
    try:
        with urllib.request.urlopen(urllib.request.Request("https://ntfy.sh", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}), timeout=15) as r:
            log(f"ntfy {r.status}: {title}")
    except Exception as e: log(f"ntfy error {e}")
SEP = "━━━━━━━━━━━━"
def trade_lines(story, wick, orders, stop, tg):
    avg = sum(p for p, _ in orders) / len(orders); nums = ["1️⃣", "2️⃣", "3️⃣"]
    pc = lambda x: f"{(x / avg - 1) * 100:+.1f}%"
    L = [story, SEP]
    if wick: L.append(f"📍 طرف الذيل المتوقع: {fp(wick[0])} – {fp(wick[1])}")
    if len(orders) == 1: L.append(f"🛒 الدخول: {fp(orders[0][0])} (الحين)")
    else: L.append("🛒 الدخول (أوامر محددة): " + "  ".join(f"{nums[i]} {fp(p)} ({t})" for i, (p, t) in enumerate(orders)))
    L += [f"🛑 الوقف: {fp(stop)} ({pc(stop)})", "🎯 الأهداف — بيع ثلث عند كل هدف:",
          "   " + "  ".join(f"{nums[i]} {fp(t)} ({pc(t)})" for i, t in enumerate(tg)),
          "🔒 بعد الهدف 1 ارفع الوقف لسعر دخولك", SEP]
    return L
def universe():
    syms, names = [], {}
    for off in range(0, 750, 250):
        q = yf.screen(EquityQuery("eq", ["exchange", "SAU"]), size=250, offset=off).get("quotes", [])
        for x in q:
            s = x["symbol"]
            if s.startswith("96") or s.startswith("97"): continue          # نمو — نتجاهلها
            syms.append(s); names[s] = x.get("shortName") or x.get("longName") or s
        if len(q) < 250: break
    return syms, names
def bars3(df):
    return df.resample("3min").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
def analyze(sym, name, d, st):
    d = d.dropna(subset=["Close"])
    if len(d) < 30: return 0
    turn = float((d["Close"] * d["Volume"]).sum())
    if turn < MIN_TURN: return 0
    hi_t = d["High"].idxmax(); hi = float(d["High"].max())
    before = d[d.index < hi_t]; after = d[d.index > hi_t]
    if len(before) < 3 or len(after) < 6: return 0
    base = float(before["Low"].min()); rng = hi - base
    if rng <= 0 or (hi / base - 1) * 100 < MIN_RUN: return 0
    z38, z50, z618 = hi - .382 * rng, hi - .5 * rng, hi - .618 * rng
    stop = z618 * .995; t1, t2, t3 = hi - .236 * rng, hi, hi + .272 * rng
    if float(after["Low"].min()) < stop: return 0
    p = float(d["Close"].iloc[-1]); rk = f"{sym}|{fp(hi)}"; seen = st["seen"]
    code = sym.replace(".SR", ""); click = f"https://www.tradingview.com/chart/?symbol=TADAWUL:{code}"
    story = f"🚀 {name}: طلع اليوم من {fp(base)} إلى {fp(hi)} (+{(hi / base - 1) * 100:.1f}%) | سيولة {turn / 1e6:.0f} مليون ريال"
    b3 = bars3(after)
    tail = ["⏱️ بيانات متأخرة ~15 دقيقة — تأكد من السعر في دراية", f"🕒 {now():%H:%M} بتوقيت الرياض"]
    if len(b3) >= 2 and rk + "|red" not in seen and z38 < p <= z38 * 1.06:
        k = 0
        while k < min(3, len(b3)) and b3["Close"].iloc[-1 - k] < b3["Open"].iloc[-1 - k]: k += 1
        drop = (b3["Close"].iloc[-1] / b3["Open"].iloc[-k] - 1) * 100 if k else 0
        if k >= 1 and drop <= -1.0:
            seen[rk + "|red"] = time.time()
            send(f"🇸🇦🔻 {code} {name} نازل للطلب — حط أوامرك | {fp(p)}", "\n".join(trade_lines(
                story + f"\n📉 الحين نازل {k} شموع ({drop:.1f}%)", (z50, z38), [(z38, "نص"), (z50, "نص")], stop, (t1, t2, t3)) + tail), click)
            return 1
    if len(b3):
        o, h, l, c = (float(b3[x].iloc[-1]) for x in ("Open", "High", "Low", "Close"))
        rg = h - l; lower = min(o, c) - l; wk = rk + "|wick"
        if rg > 0 and rg / c * 100 >= 0.8 and stop < l <= z38 * 1.005 and lower >= .5 * rg and c >= l + .6 * rg and c >= z618 \
                and seen.get(wk, 0) < 2 and st.get("lastbar", {}).get(sym) != str(b3.index[-1]):
            seen[wk] = seen.get(wk, 0) + 1; st.setdefault("lastbar", {})[sym] = str(b3.index[-1])
            send(f"🇸🇦✅ {code} {name} ارتد بذيل — ادخل الحين | {fp(c)}", "\n".join(trade_lines(
                story + f"\n🕯️ نزل بذيل لين {fp(l)} ورجع قفل {fp(c)} (منطقة الطلب {fp(z50)} – {fp(z38)})", None, [(c, "الحين")], max(l * .995, stop), (t1, t2, t3)) + tail), click)
            return 1
    return 0
def main():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    day = f"{now():%Y-%m-%d}"
    if st.get("day") != day: st = {"day": day, "seen": {}, "n": 0}
    syms, names = universe(); log(f"الأسهم: {len(syms)}")
    if not st.get("hello") and not DRY:
        st["hello"] = 1
        send("🇸🇦 بدأ البوت على السوق السعودي", "🔻 حط أوامرك (نازل للطلب) — ✅ ادخل الحين (ارتد بذيل)\n📍 طرف الذيل 38.2%–50% من طلعة اليوم\n🔍 أسهم تاسي بسيولة 3 مليون ريال+ طلعت 4%+ من قاع اليوم\n⏱️ البيانات متأخرة ~15 دقيقة", "https://www.tadawul.com.sa")
    t_end = time.time() + int(os.environ.get("RUN_SEC", 54 * 60))
    while time.time() < t_end:
        n = now(); m = n.hour * 60 + n.minute
        if n.weekday() not in (6, 0, 1, 2, 3) or not (10 * 60 + 5 <= m <= 15 * 60 + 20): log("السوق مقفل"); break
        t0 = time.time(); sent = 0
        try:
            dl = yf.download(syms, period="1d", interval="1m", group_by="ticker", progress=False, threads=True, auto_adjust=False)
            for s in syms:
                if st["n"] + sent >= DAY_CAP: break
                try: sent += analyze(s, names.get(s, s), dl[s], st)
                except Exception: pass
            st["n"] += sent
            log(f"فحص {len(syms)} سهم | تنبيهات {sent} | {time.time() - t0:.0f}ث")
        except Exception as e: log(f"error {e}")
        json.dump(st, open(STATE, "w"))
        if DRY: break
        time.sleep(max(5, 60 - (time.time() - t0)))
    json.dump(st, open(STATE, "w"))
if __name__ == "__main__":
    main()
