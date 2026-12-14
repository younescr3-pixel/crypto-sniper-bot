"""إعادة تشغيل تنبيهات اليوم (🔻 🟢 ✅) على كل الأسهم اللي طارت + النتيجة"""
import importlib.util, re, yfinance as yf, pandas as pd, numpy as np
from datetime import datetime, timezone
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
NY = S.NY
uni = S.broad_list(yf); print("universe", len(uni), flush=True)
today = datetime.now(NY).date()
data = {}
for k in range(0, len(uni), 200):
    ch = uni[k:k + 200]
    try:
        dl = yf.download(ch, period="2d", interval="1m", prepost=True, group_by="ticker", progress=False, threads=True, auto_adjust=False)
    except Exception as e:
        print("dl", e); continue
    for s in ch:
        try:
            d = dl[s].dropna(subset=["Close"])
        except Exception:
            continue
        if d.empty: continue
        et = d.index.tz_convert(NY)
        t = d[et.date == today]; pv = d[(et.date < today) & ((et.hour * 60 + et.minute) < 960)]
        if len(t) < 30 or pv.empty: continue
        pc = float(pv["Close"].iloc[-1])
        if 0.7 <= pc <= 5 and float(t["High"].max()) >= pc * 1.15:
            data[s] = d
print("runners", len(data), flush=True)
clock = [0.0]
S.time.time = lambda: clock[0]
alerts = []
cur = {}
def fake_send(title, msg, **k):
    alerts.append(dict(sym=cur["s"], t=cur["t"], title=title, msg=msg))
S.send = fake_send
S.find_exchange = lambda *a: None
S.latest_news = lambda *a: None
for s, d in data.items():
    st = {"hunter": {}, "watch": {}}
    et = d.index.tz_convert(NY)
    idx = np.where(et.date == today)[0]
    for j in idx[15:]:
        now = d.index[j].to_pydatetime() + pd.Timedelta(seconds=40)
        clock[0] = now.timestamp(); cur.update(s=s, t=d.index[j])
        try:
            S.check_demand(yf, st, s, d.iloc[:j + 1], now)
        except Exception as e:
            pass
print("alerts", len(alerts), flush=True)
num = lambda x: float(x)
def nums(pat, txt):
    return [float(v) for v in re.findall(pat, txt)]
rows = []
for a in alerts:
    d = data[a["sym"]]; after = d[d.index > a["t"]]
    m = a["msg"]; kind = a["title"][0]
    tg = nums(r"([\d.]+) \([+-]\d+%\)", m.split("الأهداف:")[1].split("\n")[0]) if "الأهداف:" in m else []
    stop = nums(r"الوقف: (?:كسر |تحت طرف الذيل )?([\d.]+)", m)
    stop = stop[0] if stop else None
    if kind == "🔻":
        lv = nums(r"[123]️⃣ ([\d.]+)", m)
    elif kind == "🟢":
        lv = nums(r"\(Limit\): ([\d.]+)", m)
    else:
        lv = nums(r"دخول: ([\d.]+)", m)
    filled, res, entry = [], "ما نفّذ", None
    t1 = tg[0] if tg else None
    stopped = hit = False; last = float(after["Close"].iloc[-1]) if len(after) else None
    if kind == "✅":
        filled = lv; entry = lv[0]
        seq = after
    else:
        seq = after
    for ts, b in seq.iterrows():
        if kind != "✅":
            for x in lv:
                if x not in filled and b["Low"] <= x:
                    filled.append(x)
        if filled:
            entry = sum(filled) / len(filled)
            if stop and b["Low"] <= stop:
                stopped = True; break
            if t1 and b["High"] >= t1:
                hit = True; break
    if filled:
        if hit: res, pnl = "🎯 هدف1", (t1 / entry - 1) * 100
        elif stopped: res, pnl = "🛑 وقف", (stop / entry - 1) * 100
        else: res, pnl = "⏳ مفتوحة", (last / entry - 1) * 100
    else:
        pnl = None
    rows.append(dict(time=pd.Timestamp(a["t"]).tz_convert(S.RIYADH).strftime("%H:%M"), sym=a["sym"], kind=kind,
                     orders="/".join(f"{x:.2f}" for x in lv), filled=len(filled), entry=round(entry, 3) if entry else None,
                     stop=stop, t1=t1, result=res, pnl=round(pnl, 1) if pnl is not None else None))
df = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(df.to_string(index=False))
for k, g in df.groupby("kind"):
    f = g[g["pnl"].notna()]
    print(f"\n{k}: تنبيهات {len(g)} | نفّذ {len(f)} | هدف1 {(f['result'] == '🎯 هدف1').sum()} | وقف {(f['result'] == '🛑 وقف').sum()} | مفتوحة {(f['result'] == '⏳ مفتوحة').sum()} | متوسط {f['pnl'].mean():+.1f}% | مجموع {f['pnl'].sum():+.0f}%")
