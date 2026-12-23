"""📰 إحصائية الأخبار: وش صار للسهم بعد تنبيه الخبر؟"""
import json, yfinance as yf, pandas as pd
from datetime import timedelta
A = json.load(open("tests/news_alerts.json"))
rows = []
cache = {}
for a in A:
    t = pd.Timestamp(a["ts"])
    sym = a["sym"]
    key = (sym, str(t.date()))
    if key not in cache:
        try:
            d = yf.Ticker(sym).history(start=(t - timedelta(days=4)).date(), end=(t + timedelta(days=2)).date(),
                                       interval="1m", prepost=True, auto_adjust=False)
            d.index = d.index.tz_convert("UTC")
        except Exception as e:
            d = None
        cache[key] = d
    d = cache[key]
    if d is None or d.empty:
        continue
    before = d[d.index <= t]
    after = d[d.index > t]
    if before.empty or len(after) < 5:
        continue
    p0 = float(before["Close"].iloc[-1])
    prev_days = d[d.index.date < t.date()]
    pc = float(prev_days["Close"].iloc[-1]) if len(prev_days) else None
    def win(m):
        w = after[after.index <= t + timedelta(minutes=m)]
        return (float(w["High"].max()) / p0 - 1) * 100 if len(w) else None, (float(w["Low"].min()) / p0 - 1) * 100 if len(w) else None
    up15, dn15 = win(15); up60, dn60 = win(60); up240, dn240 = win(240)
    # هل وصل +10% قبل −7%؟ (من سعر التنبيه)
    res = "لا شي"
    for _, b in after[after.index <= t + timedelta(minutes=240)].iterrows():
        if b["Low"] <= p0 * 0.93:
            res = "−7% أول"; break
        if b["High"] >= p0 * 1.10:
            res = "+10% أول"; break
    rows.append(dict(sym=sym, type=a["type"], ts=a["ts"][5:16], p0=p0,
                     pre=(p0 / pc - 1) * 100 if pc else None, up15=up15, up60=up60, up240=up240, dn60=dn60, res=res))
df = pd.DataFrame(rows)
pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200)
print(df.round(1).to_string(index=False))
print("\n=== الملخص ===")
print(f"عدد الأخبار المقاسة: {len(df)} من {len(A)}")
for c in ("pre", "up15", "up60", "up240", "dn60"):
    print(f"{c}: الوسيط {df[c].median():.1f}% | المتوسط {df[c].mean():.1f}%")
print("طلع +5% خلال ساعة:", int((df.up60 >= 5).sum()), "| +10% خلال ساعة:", int((df.up60 >= 10).sum()), "| +20% خلال 4 ساعات:", int((df.up240 >= 20).sum()))
print("نزل −7% خلال ساعة:", int((df.dn60 <= -7).sum()))
print("أيهم أول خلال 4 ساعات:", df.res.value_counts().to_dict())
print("\nحسب الحركة قبل الخبر:")
df["prebin"] = pd.cut(df.pre, [-100, 5, 20, 1000], labels=["ما تحرك قبل (<5%)", "تحرك 5-20%", "طار قبل الخبر (>20%)"])
print(df.groupby("prebin", observed=True).agg(n=("sym", "count"), up60=("up60", "median"), dn60=("dn60", "median"),
      win=("res", lambda s: (s == "+10% أول").sum()), loss=("res", lambda s: (s == "−7% أول").sum())).round(1).to_string())
print("\nحسب نوع الخبر:")
print(df.groupby("type").agg(n=("sym", "count"), up60=("up60", "median"),
      win=("res", lambda s: (s == "+10% أول").sum()), loss=("res", lambda s: (s == "−7% أول").sum())).sort_values("n", ascending=False).round(1).to_string())
