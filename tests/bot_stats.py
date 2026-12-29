"""📊 تقرير الأسبوع: يقيس كل تنبيهات الدخول من سجلات البوت ويرسل ملخص على ntfy"""
import json, os, re, subprocess, sys, urllib.request
from datetime import datetime, timedelta, timezone
import pandas as pd, yfinance as yf

REPO = os.getenv("GITHUB_REPOSITORY", "younescr3-pixel/crypto-sniper-bot")
NY = "America/New_York"
SEND = False
now = datetime.now(timezone.utc)
monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


since = os.getenv("SINCE") or "2026-12-14" or monday.strftime("%Y-%m-%d")
monday = datetime.fromisoformat(since).replace(tzinfo=timezone.utc)

def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True).stdout

runs = []
for page in range(1, 6):
    js = json.loads(gh("api", f"repos/{REPO}/actions/workflows/bot.yml/runs?created=>={since}&per_page=100&page={page}") or "{}")
    rs = js.get("workflow_runs", [])
    for r in rs:
        try:
            a = datetime.fromisoformat(r["run_started_at"].replace("Z", "+00:00"))
            b = datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))
            if (b - a).total_seconds() > 240:
                runs.append(r["id"])
        except Exception:
            pass
    if len(rs) < 100:
        break
print(f"تشغيلات: {len(runs)} منذ {since}")

num = r"([0-9]*\.?[0-9]+)"
A, seen = [], set()
for rid in runs:
    log = gh("run", "view", "-R", REPO, str(rid), "--log")
    for line in log.splitlines():
        if "ALERTBODY" not in line:
            continue
        mt = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", line)
        txt = line.split("ALERTBODY ", 1)[1]
        title, _, body = txt.partition(" ¦ ")
        k = title[:1]
        if k not in "🔻🧱⚡📰🚀🔨🟩" or title.startswith("🧪"):
            continue
        ms = re.search(r"\|\s*([A-Z][A-Z.]{0,5})\s*\|", title) or re.search(r"^📰\s*([A-Z][A-Z.]{0,5})\s*—", title) \
            or re.search(r"^\S+\s+([A-Z][A-Z.]{0,5})\b", title)
        e = re.search(r"(?:ادخل|الدخول:)\s*" + num, body)
        s = re.search(r"(?:وقف|الوقف:)\s*" + num, body)
        tg = re.search(r"🎯\s*" + num + r"[^|¦]*\|\s*" + num + r"[^|¦]*\|\s*" + num, body)
        if not (mt and ms and e and s and tg):
            continue
        vol = re.search(r"حجم ×" + num, body)
        vd = re.search(r"السهم:\s*(قوي|متوسط|ضعيف)", body)
        a = {"ts": mt.group(1) + "Z", "kind": k, "sym": ms.group(1), "entry": float(e.group(1)), "stop": float(s.group(1)),
             "tg": [float(tg.group(i)) for i in (1, 2, 3)], "vol": float(vol.group(1)) if vol else None, "vd": vd.group(1) if vd else "-"}
        key = (a["kind"], a["sym"], a["entry"], a["ts"][:10])
        if key not in seen:
            seen.add(key); A.append(a)
print(f"تنبيهات: {len(A)}")

syms = sorted({a["sym"] for a in A}); data = {}
start = (monday - timedelta(days=1)).date(); end = (now + timedelta(days=1)).date()
import requests, time as _t
HH={"APCA-API-KEY-ID":os.getenv("ALPACA_KEY"),"APCA-API-SECRET-KEY":os.getenv("ALPACA_SECRET")}
endz=(now-timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
for k in range(0,len(syms),30):
    p={"symbols":",".join(syms[k:k+30]),"timeframe":"1Min","start":f"{start}T00:00:00Z","end":endz,"feed":"sip","limit":10000}
    out={}
    while True:
        r=requests.get("https://data.alpaca.markets/v2/stocks/bars",headers=HH,params=p)
        if r.status_code==429: _t.sleep(3); continue
        j=r.json()
        for kk,v in (j.get("bars") or {}).items(): out.setdefault(kk,[]).extend(v)
        if not j.get("next_page_token"): break
        p["page_token"]=j["next_page_token"]
    for sy,v in out.items():
        d=pd.DataFrame(v); d.index=pd.to_datetime(d["t"],utc=True)
        data[sy]=d.rename(columns={"o":"Open","h":"High","l":"Low","c":"Close","v":"Volume"})
B = 267.0; rows = []
for a in A:
    d = data.get(a["sym"])
    if d is None or d.empty:
        continue
    t0 = pd.Timestamp(a["ts"]); et0 = t0.tz_convert(NY)
    fut = d[(d.index > t0) & (d.index.tz_convert(NY).date == et0.date())]
    if len(fut) < 3:
        continue
    e, stop, tg = a["entry"], a["stop"], a["tg"]
    fill = None; hit = 0; sold = 0; pnl = 0; cur = stop; res = None
    for t, r in fut.iterrows():
        if fill is None:
            if r["Low"] <= e:
                fill = t
                if r["Low"] <= cur:
                    res = "وقف"; pnl = cur / e - 1; break
            elif r["High"] >= tg[1]:
                res = "طار بدون ما ينفذ"; break
            continue
        if r["Low"] <= cur:
            pnl += (1 - sold) * (cur / e - 1); res = "وقف" if hit == 0 else f"هدف{hit}"; break
        while hit < 3 and r["High"] >= tg[hit]:
            pnl += (1 / 3) * (tg[hit] / e - 1); sold += 1 / 3; hit += 1; cur = max(cur, e)
        if hit == 3:
            res = "هدف3"; break
    if res is None:
        if fill is None:
            res = "ما تنفذ"
        else:
            pnl += (1 - sold) * (float(fut["Close"].iloc[-1]) / e - 1); res = f"هدف{hit}" if hit else "مفتوح"
    fm = fill.tz_convert(NY).hour * 60 + fill.tz_convert(NY).minute if fill is not None else 0
    fee = 0 if (fill is None or 570 <= fm < 960) else 4.57
    rows.append(dict(kind=a["kind"], sym=a["sym"], fill=fill is not None, res=res, usd=B * pnl - fee if fill is not None else 0,
                     vol=a["vol"], day=str(et0.date()), vd=a["vd"], px=e, sess=("بري" if et0.hour*60+et0.minute<570 else "رسمي" if et0.hour*60+et0.minute<960 else "أفتر")))
df = pd.DataFrame(rows)
if df.empty:
    print("ما فيه بيانات"); sys.exit(0)
NAMES = {"🔻": "نازل لمنطقة الطلب", "🧱": "ارتداد من الدعم", "⚡": "بداية حركة", "📰": "أخبار", "🚀": "اختراق ثاني",
         "🔨": "مطرقة", "🟩": "ابتلاعية"}
L = []; stats = []
for k, g in df.groupby("kind"):
    f = g[g.fill]; w = f.res.str.startswith("هدف").sum(); s_ = (f.res == "وقف").sum()
    rate = w / max(w + s_, 1) * 100
    stats.append((k, len(g), len(f), w, s_, rate, g.usd.sum()))
stats.sort(key=lambda x: -x[6])
for k, n, nf, w, s_, rate, usd in stats:
    L.append(f"{k} {NAMES.get(k, k)}: {n} تنبيه | تنفذ {nf} | نجاح {rate:.0f}% | {'+' if usd >= 0 else '−'}${abs(usd):.0f}")
tot = df.usd.sum()
L += ["", f"💰 المجموع: {'+' if tot >= 0 else '−'}${abs(tot):.0f} (267$ للصفقة، بيع ثلث عند كل هدف، بعد الرسوم)"]
best, worst = stats[0], stats[-1]
L.append(f"🏆 الأفضل: {best[0]} {NAMES.get(best[0], '')} | ⚠️ الأضعف: {worst[0]} {NAMES.get(worst[0], '')}")
v = df[df.vol.notna() & df.fill]
if len(v) >= 6:
    hi_, lo_ = v[v.vol >= 5], v[v.vol < 5]
    r_ = lambda x: (x.res.str.startswith("هدف").sum() / max(len(x[x.res.str.startswith("هدف") | (x.res == "وقف")]), 1) * 100)
    L.append(f"📊 حجم ×5+: نجاح {r_(hi_):.0f}% ({len(hi_)}) | أقل: {r_(lo_):.0f}% ({len(lo_)})")
L.append(f"📅 من {since} — محاكاة على بيانات ياهو")
msg = "\n".join(L)
print(msg)
def grp(col):
    for k,g in df.groupby(["kind",col]):
        f=g[g.fill]; w=f.res.str.startswith("هدف").sum(); s_=(f.res=="وقف").sum()
        print("BRK",col,k[0],k[1],"n=",len(g),"fill=",len(f),"win=",w,"stop=",s_,"usd=%.0f"%g.usd.sum())
df["pb"]=pd.cut(df.px,[0,1,2,3.5,100],labels=["<1","1-2","2-3.5",">3.5"]).astype(str)
for c in ["sess","vd","pb"]: grp(c)
for r in rows: print("ROWX",r["day"],r["kind"],r["sym"],r["sess"],r["vd"],"%.2f"%r["px"],r["res"],"%.1f"%r["usd"])
if SEND:
    req = urllib.request.Request("https://ntfy.sh", data=json.dumps({"topic": "YOUNES17", "title": "📊 تقرير الأسبوع",
                                 "message": msg, "priority": 3, "tags": []}).encode(), headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=20).status)
