"""🪙 تجربة الويكند: نفس طريقة منطقة الطلب وطرف الذيل على العملات الرقمية (OKX)
🔻 حط أوامرك (نازل للطلب) — ✅ ادخل الحين (ارتد بذيل) | طرف الذيل 38.2%–50% حسب إحصائية الأسبوع"""
import json, time, os, urllib.request, datetime as dt
NTFY = "YOUNES17"; STATE = "crypto_state.json"
RIYADH = dt.timezone(dt.timedelta(hours=3))
UNTIL = dt.datetime(2026, 12, 21, 12, 0, tzinfo=RIYADH)       # التجربة لين الاثنين الظهر
RUN_SEC = int(os.environ.get("RUN_SEC", 54 * 60))
STABLE = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "PYUSD", "EURT", "USDE", "USDD", "BUSD", "XAUT", "PAXG", "USDG", "RLUSD", "EUR", "USDQ", "AUSD"}
MIN_VOL = 1_000_000      # سيولة 24 ساعة 1 مليون$+
MIN_RUN = 15.0           # طلعة 15%+ في آخر 5 ساعات
DAY_CAP = 40
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read())
def fp(x):
    return f"{x:.2f}" if x >= 100 else (f"{x:.4f}" if x >= 1 else f"{x:.5g}")
def log(m): print(datetime_now().strftime("%H:%M:%S"), m, flush=True)
def datetime_now(): return dt.datetime.now(RIYADH)
DRY = os.environ.get("DRY") == "1"
def send(title, body, click):
    if DRY:
        print("DRY", title, "\n" + body, flush=True); return
    payload = {"topic": NTFY, "title": title, "message": body, "priority": 4, "tags": ["coin"], "click": click}
    try:
        with urllib.request.urlopen(urllib.request.Request("https://ntfy.sh", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}), timeout=15) as r:
            log(f"ntfy {r.status}: {title}")
    except Exception as e:
        log(f"ntfy error {e}: {title}")
    print("ALERTBODY " + title + " ¦ " + body.replace("\n", " ¦ "), flush=True)
SEP = "━━━━━━━━━━━━"
def trade_lines(story, wick, orders, stop, tg):
    avg = sum(p for p, _ in orders) / len(orders); nums = ["1️⃣", "2️⃣", "3️⃣"]
    pc = lambda x: f"{(x / avg - 1) * 100:+.0f}%"
    L = [story, SEP]
    if wick: L.append(f"📍 طرف الذيل المتوقع: {fp(wick[0])} – {fp(wick[1])}")
    if len(orders) == 1: L.append(f"🛒 الدخول: {fp(orders[0][0])} (الحين)")
    else: L.append("🛒 الدخول (أوامر محددة Limit): " + "  ".join(f"{nums[i]} {fp(p)} ({t})" for i, (p, t) in enumerate(orders)))
    L += [f"🛑 الوقف: {fp(stop)} ({pc(stop)})", "🎯 الأهداف — بيع ثلث عند كل هدف:",
          "   " + "  ".join(f"{nums[i]} {fp(t)} ({pc(t)})" for i, t in enumerate(tg)),
          "🔒 بعد الهدف 1 ارفع الوقف لسعر دخولك", SEP]
    return L
def tickers():
    out = []
    for d in get("https://www.okx.com/api/v5/market/tickers?instType=SPOT")["data"]:
        inst = d["instId"]
        if not inst.endswith("-USDT"): continue
        base = inst[:-5]
        if base in STABLE or base.endswith(("3L", "3S", "UP", "DOWN")): continue
        try:
            last, hi, lo, vol = float(d["last"]), float(d["high24h"]), float(d["low24h"]), float(d["volCcy24h"])
        except Exception: continue
        if lo <= 0 or vol < MIN_VOL: continue
        out.append((inst, base, last, hi, lo, vol))
    return out
def candles(inst):
    rows = get(f"https://www.okx.com/api/v5/market/candles?instId={inst}&bar=1m&limit=300")["data"]
    rows = [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7])) for r in rows][::-1]  # ts,o,h,l,c,quoteVol
    return rows
def bars3(rows):
    out = {}
    for ts, o, h, l, c, v in rows:
        k = ts // 180000
        if k not in out: out[k] = [k * 180000, o, h, l, c, v]
        else:
            b = out[k]; b[2] = max(b[2], h); b[3] = min(b[3], l); b[4] = c; b[5] += v
    return [out[k] for k in sorted(out)]
def analyze(inst, base, vol, st):
    rows = candles(inst)
    if len(rows) < 60: return
    his = [r[2] for r in rows]; hi_i = max(range(len(rows)), key=lambda i: his[i]); hi = his[hi_i]
    if hi_i < 5 or len(rows) - hi_i < 10: return
    bot = min(r[3] for r in rows[:hi_i]); rng = hi - bot
    if rng <= 0 or (hi / bot - 1) * 100 < MIN_RUN: return
    z38, z50, z618 = hi - .382 * rng, hi - .5 * rng, hi - .618 * rng
    stop = z618 * 0.97; t1, t2, t3 = hi - .236 * rng, hi, hi + .272 * rng
    after = rows[hi_i + 1:]
    if min(r[3] for r in after) < stop: return               # الطلعة انكسرت
    p = rows[-1][4]; runkey = f"{inst}|{fp(hi)}"
    seen = st["seen"]; now_ms = rows[-1][0]
    b3 = [b for b in bars3(rows[hi_i:]) if b[0] + 180000 <= now_ms + 60000]   # شموع 3د مقفلة بعد القمة
    run_txt = f"🚀 طارت من {fp(bot)} إلى {fp(hi)} (+{(hi / bot - 1) * 100:.0f}%) في آخر {max(1, (len(rows) - 0) // 60)} ساعات | سيولة 24س {vol / 1e6:.1f} مليون$"
    click = f"https://www.tradingview.com/chart/?symbol=OKX:{base}USDT"
    # 🔻 نازل للطلب — حط أوامرك (مرة لكل طلعة)
    if len(b3) >= 3 and (runkey + "|red") not in seen and z38 < p <= z38 * 1.12:
        k = 0
        while k < min(3, len(b3)) and b3[-1 - k][4] < b3[-1 - k][1]: k += 1
        drop = (b3[-1][4] / b3[-k][1] - 1) * 100 if k else 0
        if k >= 3 or (k >= 1 and drop <= -4):
            seen[runkey + "|red"] = time.time()
            send(f"🪙🔻 {base} نازل للطلب — حط أوامرك | {fp(p)}", "\n".join(trade_lines(
                run_txt + f"\n📉 الحين نازل {k} شموع ({drop:.0f}%)", (z50, z38), [(z38, "نص"), (z50, "نص")], stop, (t1, t2, t3))
                + ["💡 تجربة — راقب بس، لا تدخل بفلوس", f"🕒 {datetime_now():%H:%M} بتوقيت الرياض"]), click)
            return 1
    # ✅ ارتد بذيل — ادخل الحين (مرتين بالكثير لكل طلعة)
    if b3:
        t, o, h, l, c, v = b3[-1]
        rg = h - l; lower = min(o, c) - l; wk = runkey + "|wick"
        if rg > 0 and rg / c * 100 >= 1.5 and stop < l <= z38 * 1.01 and lower >= .5 * rg and c >= l + .6 * rg and c >= z618 \
                and seen.get(wk, {}).get("n", 0) < 2 and seen.get(wk, {}).get("bar") != t and now_ms - t < 5 * 60000:
            seen[wk] = {"n": seen.get(wk, {}).get("n", 0) + 1, "bar": t, "ts": time.time()}
            send(f"🪙✅ {base} ارتد بذيل — ادخل الحين | {fp(c)}", "\n".join(trade_lines(
                run_txt + f"\n🕯️ نزل بذيل لين {fp(l)} ورجع قفل {fp(c)} (منطقة الطلب {fp(z50)} – {fp(z38)})", None, [(c, "الحين")], l * 0.99, (t1, t2, t3))
                + ["💡 تجربة — راقب بس، لا تدخل بفلوس", f"🕒 {datetime_now():%H:%M} بتوقيت الرياض"]), click)
            return 1
def main():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {"seen": {}, "cnt": {}}
    if datetime_now() > UNTIL:
        log("انتهت التجربة"); open("STOP", "w").write("1"); return
    if not st.get("hello"):
        st["hello"] = 1
        send("🪙 بدأت تجربة الكريبتو", "🔻 حط أوامرك (نازل للطلب) — ✅ ادخل الحين (ارتد بذيل)\n📍 طرف الذيل 38.2%–50% من الطلعة\n🔍 عملات OKX بسيولة 1 مليون$+ طارت 15%+ في آخر 5 ساعات\n💡 تجربة لين الاثنين — راقب بس", "https://www.okx.com")
    t_end = time.time() + RUN_SEC
    while time.time() < t_end:
        t0 = time.time()
        day = f"{datetime_now():%Y-%m-%d}"; n_today = st["cnt"].get(day, 0)
        try:
            tk = tickers()
            cands = sorted([x for x in tk if (x[3] / x[4] - 1) * 100 >= MIN_RUN], key=lambda x: -x[5])[:40]
            sent = 0
            for inst, base, last, hi, lo, vol in cands:
                if n_today + sent >= DAY_CAP: break
                try: sent += analyze(inst, base, vol, st) or 0
                except Exception as e: log(f"{inst}: {e}")
                time.sleep(0.12)
            st["cnt"][day] = n_today + sent
            log(f"فحص {len(tk)} عملة | مرشحة {len(cands)} | تنبيهات {sent}")
        except Exception as e:
            log(f"error {e}")
        for k in list(st["seen"]):
            v = st["seen"][k]; ts = v if isinstance(v, (int, float)) else v.get("ts", 0)
            if time.time() - ts > 86400: del st["seen"][k]
        json.dump(st, open(STATE, "w"))
        time.sleep(max(5, 60 - (time.time() - t0)))
if __name__ == "__main__":
    main()
