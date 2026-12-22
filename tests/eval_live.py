"""يسحب تنبيهات اليوم من ntfy (آخر 12 ساعة) ويحولها لـ today_alerts.json ثم يشغّل eval_today"""
import json, re, urllib.request, runpy
from datetime import datetime, timezone
r = urllib.request.urlopen("https://ntfy.sh/YOUNES17/json?poll=1&since=12h", timeout=30).read().decode()
num = r"([0-9]*\.?[0-9]+)"
A = []
for line in r.splitlines():
    m = json.loads(line)
    if m.get("event") != "message":
        continue
    t, b = m.get("title") or "", m.get("message") or ""
    if t.startswith("🧪"):
        continue
    kind = sym = None
    mm = re.match(r"^(🔻|🧱|⚡|🚀|🔨|🟩)[^|]*\|\s*([A-Z.]+)\s*\|", t)
    if mm:
        kind, sym = mm.group(1), mm.group(2)
    mm2 = re.match(r"^📰\s*([A-Z.]+)\s*—", t)
    if mm2:
        kind, sym = "📰", mm2.group(1)
    if not kind:
        continue
    e = re.search(r"ادخل " + num, b); s = re.search(r"وقف " + num, b)
    tg = re.search(r"🎯 " + num + r" \| " + num + r" \| " + num, b)
    if not (e and s and tg):
        continue
    A.append({"ts": datetime.fromtimestamp(m["time"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind, "sym": sym,
              "p": None, "entry": float(e.group(1)), "market": False, "stop": float(s.group(1)),
              "tg": [float(tg.group(i)) for i in (1, 2, 3)]})
seen = set(); A2 = []
for a in A:                      # نشيل التكرار (نفس السهم ونفس الدخول)
    k = (a["kind"], a["sym"], a["entry"])
    if k not in seen:
        seen.add(k); A2.append(a)
print(f"تنبيهات: {len(A)} | بعد حذف التكرار: {len(A2)}")
json.dump(A2, open("tests/today_alerts.json", "w"), ensure_ascii=False)
runpy.run_path("tests/eval_today.py")
