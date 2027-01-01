"""📒 سجل التنبيهات: كل تنبيه أرسله البوت مقابل أسهم مشابهة بنفس اللحظة ما جاها تنبيه.
يقرأ سجلات البوت فقط — ما يغيّر البوت ولا يرسل شي على ntfy.

المقارنة: لكل تنبيه نختار 5 أسهم الأقرب له (السعر، طلعة اليوم، القمة، السيولة) بمعلومات قبل وقت التنبيه فقط.
ما نستبعد سهم لأنه جاه تنبيه بعدين (هذا غش من المستقبل) — نستبعد بس اللي جاه تنبيه قبل اللحظة.
"""
import csv, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np

REPO = os.getenv("GITHUB_REPOSITORY", "younescr3-pixel/crypto-sniper-bot")
NY = ZoneInfo("America/New_York")
START = date(2026, 12, 22)          # أول يوم فيه ALERTBODY بالسجلات
OUT = "tests/journal.csv"
HALF_DAYS = {"2026-12-24"}          # إغلاق 1:00 ظهراً
N_PEERS, MIN_PEERS = 5, 3
SLIP = 0.005                        # انزلاق 0.5% على كل بيع بالوقف أو آخر اليوم
CAP = 0.50                          # نقص العوائد عند ±50% عشان سهم واحد ما يقلب المتوسط
MIN_N, MIN_DAYS, HOLD = 100, 10, 0.25
NUM = r"([0-9]+\.?[0-9]*)"
COLS = ["ts", "day", "kind", "sym", "sha", "p", "chg", "run", "dol", "peers",
        "r15", "r60", "eod", "c15", "c60", "ceod", "fill", "plan", "cplan", "res"]


# ---------- قراءة التنبيهات ----------
def gh(*a):
    for k in range(4):
        r = subprocess.run(["gh", *a], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        if "log not found" in r.stderr:
            return None
        time.sleep(3 * (k + 1))
    raise RuntimeError("gh " + " ".join(a[:3]) + ": " + r.stderr[:200])


def kind_of(title):
    k = title[:1]
    if k == "🔻":
        return "🔻⭐" if "⭐" in title else "🔻🥇" if "🥇" in title else "🔻 قديم"
    return k


def parse_plan(body):
    """(أوامر، وقف، أهداف) أو None"""
    parts = [x.strip() for x in body.split("¦")]
    orders, tg, stop = [], [], None
    for x in parts:
        if m := re.match(r"🛒 أمر \d: " + NUM, x):
            orders.append(float(m[1]))
        elif x.startswith("🛒") and "الدخول" in x:
            orders += [float(v) for v in re.findall(r"️⃣ " + NUM, x)] or [float(v) for v in re.findall(r"الدخول: " + NUM, x)]
        elif (m := re.match(r"🛒 ادخل " + NUM, x)) and not orders:
            orders.append(float(m[1]))
        elif (m := re.match(r"🛑 (?:وقف|الوقف:) ?" + NUM, x)) and stop is None:
            stop = float(m[1])
        elif m := re.match(r"🎯 هدف \d: " + NUM, x):
            tg.append(float(m[1]))
        elif (m := re.match(r"🎯 " + NUM + r" \| " + NUM + r" \| " + NUM, x)) and not tg:
            tg = [float(v) for v in m.groups()]
        elif x.startswith("1️⃣") and not tg:
            tg = [float(v) for v in re.findall(r"️⃣ " + NUM, x)]
    if not orders or stop is None or len(tg) < 3 or not (stop < min(orders) and max(orders) < tg[2]):
        return None
    return orders, stop, tg[:3]


def parse_log(log, sha):
    out = []
    for line in log.splitlines():
        m = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\S* \[\d\d:\d\d:\d\d\] (?:ALERTBODY |ntfy 200: (?=👀 طلعت من تجميع))(.+)", line)
        if not m:
            continue
        title, _, body = m[2].partition(" ¦ ")
        if title[:1] not in "🔻🧱⚡📰👀":
            continue
        s = re.search(r"\|\s*([A-Z]{1,5})\s*\|", title) or re.search(r"(?:^\S+|—)\s+([A-Z]{1,5})\b", title)
        if not s:
            continue
        out.append({"ts": datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc), "kind": kind_of(title),
                    "sym": s[1], "plan": parse_plan(body), "sha": sha[:7], "title": title})
    return out


def alerts_of(day):
    a = f"{day}T08:00:00Z"
    b = f"{day + timedelta(days=1)}T02:00:00Z"
    runs, page = [], 1
    while True:
        js = json.loads(gh("api", f"repos/{REPO}/actions/workflows/bot.yml/runs?created={a}..{b}&per_page=100&page={page}"))
        runs += js["workflow_runs"]
        if len(js["workflow_runs"]) < 100:
            break
        page += 1
    f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
    runs = [r for r in runs if r["status"] == "completed" and (f(r["updated_at"]) - f(r["run_started_at"])).total_seconds() > 240]
    with ThreadPoolExecutor(6) as ex:
        raw = list(ex.map(lambda r: gh("run", "view", "-R", REPO, str(r["id"]), "--log"), runs))
    lost = sum(x is None for x in raw)
    if lost:
        print(f"   ⚠️ {day}: {lost} تشغيل بدون سجل — تنبيهاته ناقصة", flush=True)
    logs = [parse_log(x, r["head_sha"]) for x, r in zip(raw, runs) if x]
    seen, out = set(), []
    for x in sorted((x for l in logs for x in l), key=lambda x: x["ts"]):
        key = (x["kind"], x["sym"], x["title"])
        if x["ts"].astimezone(NY).date() == day and key not in seen:
            seen.add(key)
            out.append(x)
    return out, len(runs)


# ---------- الأسعار ----------
def bars(syms, start, end, tf):
    import requests
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
    fmt = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    p = {"symbols": ",".join(syms), "timeframe": tf, "start": fmt(start), "end": fmt(end), "feed": "sip", "limit": 10000}
    out = {}
    while True:
        for k in range(8):
            r = requests.get("https://data.alpaca.markets/v2/stocks/bars", headers=H, params=p, timeout=60)
            if r.ok:
                break
            time.sleep(4 if r.status_code == 429 else 2)
        r.raise_for_status()
        j = r.json()
        for s, v in (j.get("bars") or {}).items():
            out.setdefault(s, []).extend(v)
        if not j.get("next_page_token"):
            return out
        p["page_token"] = j["next_page_token"]


def assets():
    import requests
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"], "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"]}
    r = requests.get("https://paper-api.alpaca.markets/v2/assets", headers=H, params={"status": "active", "asset_class": "us_equity"}, timeout=60)
    r.raise_for_status()
    ok = lambda s: s.isalpha() and not (len(s) == 5 and s[-1] in "WRU")
    return [x["symbol"] for x in r.json() if x.get("tradable") and x["exchange"] in ("NASDAQ", "NYSE", "AMEX") and ok(x["symbol"])]


def to_arr(bs):
    """t (ثواني)، o,h,l,c، دولار"""
    t = np.array([datetime.fromisoformat(b["t"].replace("Z", "+00:00")).timestamp() for b in bs])
    a = np.array([[b["o"], b["h"], b["l"], b["c"], b["v"] * (b.get("vw") or b["c"])] for b in bs], float)
    return t, a


# ---------- القياس ----------
def snapshot(d, pc, t):
    """حالة السهم قبل اللحظة t فقط"""
    T, a = d
    i = int(np.searchsorted(T, t - 60, side="right"))       # شموع مقفلة قبل t
    if i < 3 or t - T[i - 1] > 360:
        return None                                         # ما يتداول الحين
    last = a[i - 1, 3]
    return np.array([np.log(last), np.log(last / pc), np.log(a[:i, 1].max() / pc), np.log(a[:i, 4].sum() + 1)])


SCALE = np.array([0.7, 0.10, 0.15, 1.2])                    # وحدة الفرق المقبولة لكل صفة
CALIPER = np.array([1.1, 0.25, 0.40, 2.5])                  # أبعد من كذا = مو مشابه


def entry_i(d, t):
    """أول شمعة بعد التنبيه بدقيقة كاملة — أول سعر تقدر تاخذه"""
    i = int(np.searchsorted(d[0], np.ceil(t / 60) * 60))
    return i if i < len(d[0]) and d[0][i] - t <= 360 else None


def forward(d, i, t, t_end):
    T, a = d
    p = a[i, 0]
    def at(x):
        j = int(np.searchsorted(T, x - 60, side="right")) - 1
        return float(np.clip(a[max(j, i), 3] / p - 1, -CAP, CAP))
    return at(t + 900), at(t + 3600), at(t_end)


def simulate(d, i, t_end, orders, stop, tg):
    """(تنفذ؟، الربح كنسبة من كامل الميزانية، النتيجة). بنفس الشمعة نحسب الأسوأ."""
    T, a = d
    w = 1 / len(orders)
    left, cost, qty = sorted(orders, reverse=True), 0.0, 0.0
    hit, cash, cur, unit = 0, 0.0, stop, 0.0
    last = None
    for j in range(i, len(T)):
        if T[j] >= t_end:
            break
        o, h, l, c, _ = a[j]
        last, new = c, False
        while left and hit == 0 and (l < left[0] or o <= left[0]):
            px = min(o, left.pop(0))
            cost += w; qty += w / px; new = True
        if not qty:
            if h >= tg[1]:
                return 0, 0.0, "طار بدون تنفيذ"
            continue
        if l <= cur:
            cash += qty * min(o if not new else cur, cur) * (1 - SLIP)
            return 1, cash - cost, "وقف" if hit == 0 else f"هدف{hit}"
        if new:
            continue
        if hit == 0:
            unit = qty / 3
        while hit < 3 and h >= tg[hit]:
            sell = unit if hit < 2 else qty
            cash += sell * tg[hit]; qty -= sell; hit += 1
            cur = max(cur, cost / (unit * 3))
        if hit == 3:
            return 1, cash - cost, "هدف3"
    if not cost:
        return 0, 0.0, "ما تنفذ"
    cash += qty * last * (1 - SLIP)
    return 1, cash - cost, f"هدف{hit}" if hit else "آخر اليوم"


def measure_day(day, alerts, syms):
    at = lambda h, m=0: datetime(day.year, day.month, day.day, h, m, tzinfo=NY)
    daily = {}
    for k in range(0, len(syms), 200):
        daily.update(bars(syms[k:k + 200], at(0) - timedelta(days=7), at(0) - timedelta(seconds=1), "1Day"))
    pc = {s: v[-1]["c"] for s, v in daily.items() if v}
    need = {x["sym"] for x in alerts}
    pool = [s for s, p in pc.items() if 0.10 <= p <= 15 or s in need]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(lambda k: {s: to_arr(v) for s, v in bars(pool[k:k + 40], at(4), at(20), "1Min").items()},
                          range(0, len(pool), 40)))
    data = {s: d for g in got for s, d in g.items()}
    close = at(13 if str(day) in HALF_DAYS else 16).timestamp()
    rows, skip = [], {}
    for x in alerts:
        t, s = x["ts"].timestamp(), x["sym"]
        why = None
        d = data.get(s)
        me = snapshot(d, pc[s], t) if d is not None and s in pc else None
        i = entry_i(d, t) if d is not None else None
        if me is None or i is None:
            why = "ما فيه تداول أو سعر"
        else:
            t_end = close if t < close - 900 else at(17 if str(day) in HALF_DAYS else 20).timestamp()
            before = {y["sym"] for y in alerts if y["ts"] <= x["ts"]}
            cand = []
            for q, dq in data.items():
                if q == s or q in before:
                    continue
                f = snapshot(dq, pc[q], t)
                if f is None or (abs(f - me) > CALIPER).any():
                    continue
                cand.append((float((((f - me) / SCALE) ** 2).sum()), q))
            peers = []
            for _, q in sorted(cand):
                j = entry_i(data[q], t)
                if j is not None:
                    peers.append((q, j))
                if len(peers) == N_PEERS:
                    break
            if len(peers) < MIN_PEERS:                    # طار بقوة وما له شبيه: نقيسه لحاله بدون مقارنة
                peers = []
                skip["بدون مشابه (انقاس لحاله)"] = skip.get("بدون مشابه (انقاس لحاله)", 0) + 1
        if why:
            skip[why] = skip.get(why, 0) + 1
            continue
        p = d[1][i, 0]
        r = forward(d, i, t, t_end)
        c = np.mean([forward(data[q], j, t, t_end) for q, j in peers], axis=0) if peers else None
        fill = plan = cplan = res = ""
        if x["plan"]:
            o_, s_, g_ = x["plan"]
            fill, plan, res = simulate(d, i, t_end, o_, s_, g_)
            ref = d[1][int(np.searchsorted(d[0], t - 60, side="right")) - 1, 3]      # نفس الخطة بالنسبة على المشابه
            cp = []
            for q, j in peers:
                dq = data[q]
                z = dq[1][int(np.searchsorted(dq[0], t - 60, side="right")) - 1, 3] / ref
                cp.append(simulate(dq, j, t_end, [v * z for v in o_], s_ * z, [v * z for v in g_])[1])
            cplan = round(float(np.mean(np.clip(cp, -CAP, CAP))), 5) if cp else ""
            plan = round(float(np.clip(plan, -CAP, CAP)), 5)
        rows.append(dict(zip(COLS, [x["ts"].isoformat(), str(day), x["kind"], s, x["sha"], round(p, 4),
                                    round(float(np.exp(me[1]) - 1), 4), round(float(np.exp(me[2]) - 1), 4), int(np.exp(me[3])),
                                    " ".join(q for q, _ in peers), *[round(v, 5) for v in r], *([round(float(v), 5) for v in c] if c is not None else [""] * 3),
                                    fill, plan, cplan, res])))
    return rows, skip, len(data)


# ---------- التقرير ----------
def boot(vals, days, n=4000):
    """مجال 95% للمتوسط، بإعادة سحب الأيام كاملة (تنبيهات نفس اليوم مربوطة ببعض)"""
    u = sorted(set(days))
    S = np.array([sum(v for v, d in zip(vals, days) if d == k) for k in u])
    N = np.array([days.count(k) for k in u])
    ix = np.random.default_rng(7).integers(0, len(u), (n, len(u)))
    return np.percentile(S[ix].sum(1) / N[ix].sum(1), [2.5, 97.5])


def verdict(g, key, ckey):
    days = sorted({r["day"] for r in g})
    if len(g) < MIN_N or len(days) < MIN_DAYS:
        return f"⏳ بدري ({len(g)}/{MIN_N} حالة، {len(days)}/{MIN_DAYS} أيام)"
    cut = days[int(len(days) * (1 - HOLD))]
    tr = [r for r in g if r["day"] < cut]
    ho = [r for r in g if r["day"] >= cut]
    diff = lambda z: [float(r[key]) - float(r[ckey]) for r in z]
    lo, hi = boot(diff(tr), [r["day"] for r in tr])
    h = np.mean(diff(ho))
    if lo > 0 and h > 0:
        return "✅ أفضل من المشابه" + ("" if np.mean([float(r[key]) for r in g]) > 0 else " لكن متوسطه خسارة")
    if hi < 0 and h < 0:
        return "❌ أضعف من المشابه"
    return "➖ ما فيه فرق واضح"


def report(rows):
    pc = lambda v: f"{v * 100:+.2f}%"
    print("\n💰 الخطة على كل التنبيهات (مع اللي ما لها مشابه):")
    for k in sorted({r["kind"] for r in rows if r["plan"] != ""}) + ["الكل"]:
        f = [r for r in rows if k in (r["kind"], "الكل") and r["plan"] != ""]
        v = [float(r["plan"]) for r in f]
        lo, hi = boot(v, [r["day"] for r in f])
        fl = [r for r in f if int(r["fill"])]
        w, l = sum(r["res"].startswith("هدف") for r in fl), sum(r["res"] == "وقف" for r in fl)
        solo = [float(r["plan"]) for r in f if not r["peers"]]
        print(f"  {k}: {len(f)} | متوسط {pc(np.mean(v))} [{pc(lo)} إلى {pc(hi)}] | تنفذ {len(fl)} | هدف {w} وقف {l} | 267$: {sum(v) * 267:+.0f}$"
              + (f" | بدون مشابه {len(solo)}: {pc(np.mean(solo))}" if solo else ""))
    rows = [r for r in rows if r["peers"]]
    print("\n⚖️ المقارنة بالمشابه:")
    print(f"\n📒 {len(rows)} تنبيه | {len({r['day'] for r in rows})} أيام | {min(r['day'] for r in rows)} ← {max(r['day'] for r in rows)}")
    for k in sorted({r["kind"] for r in rows}, key=lambda k: -sum(r["kind"] == k for r in rows)) + ["الكل"]:
        g = [r for r in rows if k in (r["kind"], "الكل")]
        days = [r["day"] for r in g]
        print(f"\n{k}: {len(g)} تنبيه")
        for n, a, b in (("15 دقيقة", "r15", "c15"), ("ساعة", "r60", "c60"), ("آخر اليوم", "eod", "ceod")):
            A, B = np.array([float(r[a]) for r in g]), np.array([float(r[b]) for r in g])
            lo, hi = boot(list(A - B), days)
            print(f"  {n}: التنبيه {pc(A.mean())} | المشابه {pc(B.mean())} | الفرق {pc((A - B).mean())} [{pc(lo)} إلى {pc(hi)}]")
        f = [r for r in g if r["plan"] != ""]
        if f:
            A, B = np.array([float(r["plan"]) for r in f]), np.array([float(r["cplan"]) for r in f])
            lo, hi = boot(list(A - B), [r["day"] for r in f])
            fl = [r for r in f if int(r["fill"])]
            w, l = sum(r["res"].startswith("هدف") for r in fl), sum(r["res"] == "وقف" for r in fl)
            print(f"  الخطة (أوامر+وقف+أهداف): {pc(A.mean())} | المشابه {pc(B.mean())} | الفرق {pc((A - B).mean())} [{pc(lo)} إلى {pc(hi)}]"
                  f" | تنفذ {len(fl)}/{len(f)} | هدف {w} وقف {l}")
            print("  الحكم:", verdict(f, "plan", "cplan"))
        else:
            print("  الحكم:", verdict(g, "r60", "c60"))


def main():
    old = list(csv.DictReader(open(OUT, encoding="utf-8"))) if os.path.exists(OUT) else []
    done = {r["day"] for r in old}
    now = datetime.now(NY)
    last = now.date() if now.hour * 60 + now.minute >= 20 * 60 + 70 else now.date() - timedelta(days=1)   # بس الأيام المكتملة
    syms, d = None, START
    while d <= last:
        if d.weekday() < 5 and str(d) not in done:
            al, nr = alerts_of(d)
            print(f"{d}: {nr} تشغيل، {len(al)} تنبيه، بخطة {sum(bool(x['plan']) for x in al)}", flush=True)
            if al and "--parse" not in sys.argv:
                syms = syms or assets()
                rows, skip, n = measure_day(d, al, sorted(set(syms) | {x["sym"] for x in al}))
                print(f"   انقاس {len(rows)} من {len(al)} | أسهم المقارنة {n} | تخطينا {skip}", flush=True)
                old += [{k: str(v) for k, v in r.items()} for r in rows]
            elif "--parse" in sys.argv:
                for x in al:
                    if not x["plan"]:
                        print("   بدون خطة:", x["title"][:90])
        d += timedelta(days=1)
    if "--parse" in sys.argv:
        return
    old.sort(key=lambda r: r["ts"])
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(old)
    if old:
        report(old)


if __name__ == "__main__":
    main()
