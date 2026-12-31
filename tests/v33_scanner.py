import json, os, re, sys, time
import urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "YOUNES17")
# ===== Explosion Scalper WL — نفس إعدادات المؤشر =====
VOL_X = 2.0          # Vol x
STOP_ATR = 2.0       # Stop ATR
RSI_MAX = 92.0       # RSI max
SQ_BARS = 30         # Squeeze bars
USE_SQ = True        # Squeeze filter
MAX_EXT = 3.0        # Max ATR from EMA20
BAR_MIN = 3          # فريم 3 دقايق (يتبنى من شموع الدقيقة)
# ===== الأسهم =====
MIN_PRICE = 0.01
MAX_PRICE = 5.00        # كل الأسهم من 5$ وتحت (طلب المستخدم)
MAX_START_PRICE = 10.0   # قائمة الأسهم المفحوصة لين 10$ (عشان ⚡) — باقي التنبيهات لسا تحت MAX_PRICE (طلب المستخدم 30/12)
MAX_MCAP = 10 ** 15   # كل الأسهم تحت 5$ بدون حد للقيمة السوقية
SCAN_EVERY_SEC = 15  # يفحص الشمعة وهي تتكوّن كل 15 ثانية
MIN_BAR_SEC = 20     # أقل وقت من بداية الشمعة قبل الحكم عليها
HOT_MINUTES = 90
BROAD_EVERY_SEC = 300   # يخفف الضغط على ياهو (429 Too Many Requests — 24/12)
HOT_VOL_X = 3.0      # المسح الواسع: حجم الدقيقة 3× المعتاد
HOT_MOVE = 1.5       # أو طالع 1.5% في آخر 3 دقايق
# ===== 🚀 بداية الانفجار (الشمعة وهي تتكوّن) =====
BASE_N = 30          # التجميع = آخر 30 شمعة (90 دقيقة)
BASE_MAX_W = 25.0    # عرض التجميع 25% أو أقل
MOVE_VOL_X = 3.0     # حجم الشمعة المتوقع 3× المعتاد
MOVE_COOLDOWN_MIN = 60
MOVE_MIN_UP = 2.0     # 🚀 الشمعة طالعة 2% على الأقل من افتتاحها
BREAK_MIN = 0.3       # 🚀 والسعر فوق أعلى سعر آخر 90 دقيقة
FLAT_MAX = 1.0        # التجميع عرضي: الاتجاه داخله أقل من 1% (أو ثلث عرضه)
FALL_MAX = 3.0        # مو بعد نزول: السعر قبل التجميع ما كان أعلى منه بأكثر من 3%
LONG_BASE_DAYS = 5    # تجميع طويل: السهم قاعد عند نفس المستوى 5 أيام أو أكثر
# ===== 🧲 تجميع مضارب: سيولة تدخل والسعر ثابت =====
ABS_WINDOW_MIN = 90   # آخر 90 دقيقة
ABS_MAX_RANGE = 2.5   # السعر محصور داخل 2.5%
ABS_BURST_X = 8.0     # دفعة = دقيقة حجمها 8× المعتاد (الوسيط)
ABS_BURST_DOLLARS = 10_000
ABS_BAR_RANGE = 0.7   # والدقيقة نفسها ما تحركت أكثر من 0.7%
ABS_MIN_BURSTS = 3    # 3 دفعات أو أكثر
ABS_TOTAL_DOLLARS = 50_000
ABS_LAST_MIN = 30     # آخر دفعة خلال آخر 30 دقيقة
ABS_COOLDOWN_MIN = 60
LONG_BASE_BAND = 10.0 # التجميع العرضي: أعلى وأقل سعر خلال الأيام داخل 10%
# ===== 🚀 MOMENTUM HUNTER PRO (15m) — نفس كود البايثون اللي أرسلته =====
# ===== صائد الانفجار من تحت < $5 (مخفف - 15m) — يشتغل مع الاختراق المبكر =====
B_TF = 15
B_MAX_PRICE = 5.00
B_MIN_VOL_AVG = 35_000
B_RVOL_BEFORE = 0.85
B_RVOL_BURST = 1.45
B_RANGE_LEN = 14
B_MAX_RANGE = 10.0
B_NEAR_BOT = 2.5
B_MAX_RSI = 52.0
B_ATR_LEN, B_SL_MULT = 14, 1.2
# ===== 📐 نموذج: شموع متراصة ← شمعة متجاوزة (تنبيه) ← بداية الشمعة المنفجرة (دخول) — فريم 3 دقايق =====
# ===== 🇺🇸 US STOCK EXPLOSION HUNTER (5m) — نفس الكود اللي أرسلته =====
USH_MODE = True
USH_RVOL_MIN = 1.8
USH_CONS_BARS = 8
USH_MAX_RANGE = 3.5
# ===== 🌆 قائمة الأفتر ماركت + 🌃 قائمة التداول الليلي (بيانات Alpaca متأخرة 15 دقيقة) =====
EXT_LISTS = True
WATCH_AT = (3, 45)    # 👀 أسهم للمراقبة: 3:45 فجر نيويورك (11:45 الظهر الرياض) — قبل الإغلاق + الأفتر + الليل
WATCH_MIN_UP = 10.0
WATCH_N = 8
EXT_SEND_AH = False   # 🌆 قائمة الأفتر — موقفة (تبسيط) — 🏆 بس
EXT_SEND_PM = False   # 📈 قائمة البريماركت — موقفة
EXT_SEND_ON = False   # 🌃 قائمة الليل — موقفة
EX_MIN_UP = 15.0          # طلع 15% أو أكثر عن إغلاق الجلسة الرسمية
EX_AH_DOLLARS = 50_000    # سيولة الأفتر ماركت ≥ 50 ألف $
EX_ON_DOLLARS = 20_000    # سيولة الليل ≥ 20 ألف $ (الليل أخف)
EX_LIST_N = 15
EX_AH_AT = (3, 30)        # 🌆 أفتر ماركت أمس ← نرسل 3:30 فجر نيويورك (11:30 ظهر الرياض) — طلب المستخدم
EX_PM_AT = (9, 10)        # 📈 الأكثر ارتفاعاً في البريماركت ← 9:10 نيويورك (5:10 العصر الرياض) قبل الافتتاح
EX_ON_AT = (4, 20)        # الليل ينتهي 4:00 فجر نيويورك ← نرسل 4:20 (12:20 ظهر الرياض)
# ===== 🌆 تنبيه لحظي في الأفتر ماركت (أسعار ياهو) — شمعة قوية بس =====
AH_LIVE = False  # 🌆 شمعة قوية في الأفتر — موقف (خسران في تحليل الأسبوع)
AH_CANDLE_UP = 5.0        # شمعة 3 دقايق خضراء طالعة 5% أو أكثر
AH_TOP = 0.7              # وتسكّر في أعلى 30% منها
AH_FROM_CLOSE = 5.0       # والسعر فوق إغلاق الجلسة الرسمية بـ 5% أو أكثر
AH_CALM_BEFORE = 5.0      # أول شمعة بس: قبلها ما تحرك السهم أكثر من 5% عن الإغلاق في الأفتر
AH_MIN_PRICE = 0.50
# ===== 💧 صائد السيولة من القيعان والدعوم (فريم 3 دقايق) =====
LIQ_MODE = False   # 💧 صائد السيولة — ملغي (طلب المستخدم)
LQ_NEAR_SUP = 3.0         # السعر قريب من الدعم (قاع اليوم أو قاع آخر 5 أيام) داخل 3%
LQ_VOL_X = 5.0            # شمعة الدخول: حجمها ≥ 5× المعتاد
LQ_MIN_AVG_VOL = 100_000  # صائد السيولة: بس الأسهم اللي متوسطها 100 ألف سهم+
LQ_MIN_DOLLARS = 100_000  # وفيها 100 ألف دولار أو أكثر
LQ_MIN_UP = 2.0           # والشمعة طالعة 2% أو أكثر (مو حركة تافهة)
LQ_MAX_SHARES = 100e6     # نستبعد الصناديق والشركات الكبيرة (أكثر من 100 مليون سهم)
LQ_MAX_PER_HOUR = 5       # 5 دخولات بالساعة بالكثير
LQ_MIN_PRICE = 0.50
LQ_DRY = 0.30             # خروج: 3 شموع ورا بعض حجمها < 30% من حجم شمعة الدخول
LQ_DRY_BARS = 3
LQ_ONLY_PROFIT_EXIT = True  # 🔴 الخروج الوحيد: ضعفت السيولة وأنت رابح 1%+
LQ_BE_UP = 3.0            # لو صار رابح 3% ← الوقف يرتفع على سعر الدخول
LQ_COOLDOWN_MIN = 120
# ===== 🎯 بوت المرشحين (مبني على تحليل 1,157 سهم طار +100% في سنتين) =====
CAND_MODE = True
CA_RUN_ALERT = False   # 🚀 مرشح يطير — ملغي (طلب المستخدم). قائمة 🌙 والطلب 🔻🟢✅ باقية
CA_FROM_HIGH = -80.0      # منهار: نازل 80% أو أكثر عن أعلى سعر في سنة
CA_PRIOR_RUN = 1.5        # طار قبل: يوم وصل 1.5× إغلاق اللي قبله خلال 6 شهور
CA_RVOL_PREV = 2.0        # حجم أمس ≥ ضعف المعتاد
CA_FLOAT_MAX = 20e6       # فلوت أقل من 20 مليون (نقاط زيادة تحت 10M و 5M)
CA_LIST_N = 15            # كم سهم يرسل في القائمة
CA_WATCH_N = 40           # كم سهم يراقب
CA_RUN_UP = 20.0          # 🚀 تنبيه: طلع 20% أو أكثر عن إغلاق أمس
CA_ACT_MIN = 4            # وفيه صفقات في 4 من آخر 5 دقايق
CA_TRAIL = 15.0           # 🔴 جني ربح: نزل 15% من القمة بعد التنبيه
# ===== 🕯️ الشمعة الطويلة الكبيرة الطالعة من تجميع (فريم 15 دقيقة) =====
LC_TF = 15                # فريم 15 دقيقة
LONG_MODE = True
LC_BOX_MIN = 12           # التجميع: 12 شمعة 15 دقيقة على الأقل (3 ساعات)
LC_BOX_MAX_BARS = 60
LC_BOX_PCT = 4.0          # التجميع كله داخل 4%
LC_SMALL = 0.5            # شموع التجميع صغيرة: متوسط طولها ≤ نص عرض التجميع
LC_BODY_X = 2.5           # الشمعة الطويلة: جسمها ≥ 2.5× متوسط طول الشمعة (ATR)
LC_MIN_UP = 5.0           # وطالعة 5% أو أكثر من افتتاحها
LC_VOL_X = 5.0            # زخم قوي: حجمها ≥ 5× متوسط حجم شموع 15 دقيقة
LC_MIN_DOLLARS = 100_000  # وسيولتها ≥ 100 ألف دولار
LC_BASE_DAYS = 3          # التجميع: مسار عرضي طويل 3 أيام أو أكثر
LC_BASE_BAND = 6.0        # خط مستقيم واضح: أعلى وأقل سعر في كل الأيام داخل 6%
LC_MAX_DAY_UP = 10.0      # بداية الحركة: السهم ما يكون طالع أكثر من 10% اليوم قبل الشمعة
LC_PRE_UP = 7.0           # البريماركت (بدون حجم): 7% أو أكثر وصفقات كل دقيقة
LC_MIN_PRICE = 0.50
LC_COOLDOWN_MIN = 90
LINK_WINDOW_MIN = 30      # الكسر يُحسب خلال أول 30 دقيقة من أول ما طلع فوق قمة التجميع اليوم
LINK_T3_AFTER_T2_MIN = 90 # تنبيه 3 لازم يجي بعد تنبيه 2 على نفس السهم خلال 90 دقيقة
USH_MIN_DAYS = 1          # التجميع بالأيام: يوم أو يومين أو أسبوع أو شهر (أعلى وأقل سعر داخل 10%)
PATTERN_MODE = True
PT_MIN_BARS = 10          # الشموع المتراصة: 10 شموع على الأقل (30 دقيقة)
PT_MAX_BARS = 40
PT_BOX_MAX = 3.0          # النطاق كله داخل 3%
PT_SMALL = 0.5            # متوسط طول الشمعة ≤ نص عرض النطاق (شموع صغيرة)
PT_BODY = 0.5             # الشمعة المتجاوزة: جسمها ≥ 50% من طولها
PT_VOL_X = 2.0            # وحجمها ≥ ضعف متوسط حجم الشموع المتراصة
PT_MIN_DOLLARS = 20_000   # وسيولتها ≥ 20 ألف دولار (لما يتوفر الحجم)
PT_ENTRY_BARS = 2         # الدخول: خلال الشمعتين اللي بعد المتجاوزة
PT_MIN_PRICE = 0.50       # ما نرسل أسهم السنتات (إشارات وهمية)
PT_BREAK = 1.0            # الشمعة المتجاوزة تسكّر فوق قمة النطاق بـ 1% على الأقل
PT_PRE_UP = 3.0           # في البريماركت (بدون حجم): الشمعة طالعة 3% على الأقل
PT_COOLDOWN_MIN = 90      # ما يتكرر التنبيه على نفس السهم قبل 90 دقيقة
EARLY_MODE = True         # 🚀 MOMENTUM HUNTER PRO - EARLY EXPLOSION (1m مراقبة + 15m استراتيجية)
E_MIN_RVOL = 1.8
E_BB_PERIOD, E_BB_STD = 20, 2
HUNTER_MODE = True        # يشتغل بس هذا الكود + الأخبار
H_MIN_RVOL = 1.5
H_CONS_MAX_PER_HOUR = 10  # حماية: تنبيهات التجميع 🔵 بحد أقصى 10 بالساعة (عشان ntfy ما يوقف الرسائل)
# ===== صائد الانفجار < $5 (قبل بشمعة/شمعتين + الانفجار الفعلي - 15m) — نفس كود Pine =====
PINE_MODE = True          # يشتغل بس هذا الكود + الأخبار
P_TF = 15                 # الفريم 15 دقيقة
P_MAX_PRICE = 5.00        # الحد الأقصى لسعر السهم
P_MIN_VOL_AVG = 35_000    # الحد الأدنى لمتوسط الفوليوم (15m)
P_RVOL_PRE_MIN = 1.05     # الحد الأدنى لـ RVOL قبل الانفجار
P_RVOL_PRE_MAX = 1.75     # الحد الأقصى لـ RVOL قبل الانفجار
P_RVOL_REAL = 2.00        # RVOL للانفجار الفعلي
P_RANGE_LEN = 14          # عدد شمعات التجميع
P_MAX_RANGE = 8.5         # أقصى عرض لمنطقة التجميع %
P_NEAR_TOP = 3.0          # المسافة المسموحة تحت السقف قبل الانفجار %
P_MIN_BODY = 55.0         # الحد الأدنى لنسبة جسم شمعة الانفجار %
P_MAX_WICK = 25.0         # الحد الأقصى للذيل العلوي %
P_ATR_LEN, P_SL_MULT = 14, 1.2
ENABLED = {"move", "tight"}   # 🟡 تجميع ضيق قبل الانفجار، 🚀 دخول (+ متابعة الصفقة + الأخبار)
# ===== 🟡 تجميع ضيق قبل الانفجار =====
TIGHT_BARS = 20          # آخر ساعة (20 شمعة 3 دقايق)
TIGHT_MAX = 3.0          # النطاق كله داخل 3%
TIGHT_TOP = 0.7          # والسعر يضغط على سقف النطاق (أعلى 30%)
TIGHT_MIN_ACT = 40       # فيه صفقات في 40 دقيقة على الأقل من الساعة (سهم حي مو ميت)
TIGHT_MIN_DOLLARS = 50_000   # سيولة الساعة (لما يتوفر الحجم)
TIGHT_NEAR_LOW = 5.0     # 🟡 والتجميع قريب من قاع آخر 5 أيام (ما يكون السهم طالع أصلاً)
TIGHT_COOLDOWN_MIN = 240
TIGHT_MAX_PER_HOUR = 6
# ===== متابعة الصفقة بعد 🚀 =====
EXPLODE_PCT = 5.0        # 💥 انفجار: السعر +5% فوق الدخول
CONT_STEP = 7.0          # 🔁 استمرار: قمة جديدة +7% فوق آخر قمة نبّهنا عليها
TRAIL_PCT = 4.0          # 🔴 خروج: نزل 4% من القمة بعد الانفجار
POS_MAX_HOURS = 6
DOWNTREND_DAYS = 10   # مو بعد نزول: نشوف آخر 10 أيام
# ===== 🪤 Spring (نهاية التجميع — وايكوف) =====
SPRING_GREENS = 3     # 🪤 Spring: 3 شموع خضراء أو أكثر
SPRING_MAX_REDS = 2   # يسمح بشمعة أو شمعتين حمراء بينها
SPRING_PRE_BARS = 40  # الساعتين اللي قبل الشموع لازم تكون بنفس المستوى (مو نزول ولا طلوع)
SPRING_PRE_MAX = 2.0  # كل إغلاقاتها داخل ±2% من مستوى الشموع
BOX_EXT_UP = 3.0  # بريماركت بدون حجم: لازم الاختراق 3% فوق الصندوق وكل دقيقة فيها صفقات
BOX_MAX = 3.0; BOX_MIN_BARS = 40; BOX_SMALL = 0.6; BOX_DRY = 0.6; BOX_BREAK_X = 5.0
SUPPORT_ZONE = 0.33   # الشموع لازم تكون في الثلث السفلي من التجميع = خط الدعم
SPRING_LEVEL = 1.5    # بنفس المستوى: إغلاقاتها داخل 1.5% من بعض
SPRING_BREAK = 1.0    # (قديم)
SPRING_BARS = 3       # ورجع داخل النطاق خلال 3 شموع
SPRING_VOL_X = 2.0    # بحجم 2× المعتاد
SPRING_MIN_DOLLARS = 10_000
SPRING_COOLDOWN_MIN = 120
DOWNTREND_MAX = 15.0  # إذا السعر أقل من أعلى إغلاق آخر 10 أيام بأكثر من 15% = اتجاه نازل
WATCH_DAYS = 3       # السهم يبقى في المراقبة بعد 🟡
WATCH_MIN_DOLLARS = 5_000   # 🟡: الشمعة لازم يتداول فيها 5 آلاف دولار على الأقل
MOVE_MIN_DOLLARS = 25_000   # 🚀: الشمعة لازم يتداول فيها 25 ألف دولار على الأقل
MONEY_VOL_X = 5.0           # 💵 سيولة مفاجئة: حجم الشمعة 5× المعتاد
MONEY_MIN_DOLLARS = 25_000  # و25 ألف دولار على الأقل
MONEY_COOLDOWN_MIN = 30
# ===== ⚡ سهم انفجر (معلومة، مو دخول) =====
BOOM_15M = 15.0             # طالع 15% خلال آخر 15 دقيقة
BOOM_DAY = 30.0             # أو طالع 30% عن إغلاق أمس
BOOM_MIN_DOLLARS = 100_000  # وتداول فيه 100 ألف دولار آخر 15 دقيقة
BOOM_COOLDOWN_MIN = 12 * 60   # مرة وحدة باليوم لكل سهم
# ===== 📰 الأخبار =====
NEWS_EVERY_SEC = 60  # يفحص الأخبار كل دقيقة (Benzinga عبر Alpaca، واحتياط ياهو)
NEWS_MAX_AGE_MIN = 15   # 📰 خبر جديد بس (إحصائية 23/12: الأخبار القديمة ما تحرك)
# ===== البريماركت/بعد الإغلاق (ياهو يعطي حجم صفر) =====
EXT_MIN_MOVE = 2.0   # الشمعة طالعة 2% أو أكثر
EXT_ACT_BARS = 5     # تداول في 5 من آخر 6 دقايق على الأقل
EXT_ACT_X = 2.0      # والنشاط ضعف المعتاد
RUN_MINUTES = 50
BROAD_MAX_STOCKS = 5000   # كان 2500 ويقص الأسهم القليلة التداول مثل XPON
BROAD_MIN_AVG_VOL = 5_000   # نلقط الأسهم القليلة التداول مثل MSAI و XPON
FAST_EVERY_SEC = 60
FAST_MIN_CHANGE = 8.0
UNI_EVERY_SEC = 120
SCREENS = ["day_gainers", "small_cap_gainers", "most_actives", "aggressive_small_caps"]
BASE_LIST = ["STAK", "RETO", "WQEY", "QUCY", "VEEA"]
STATE_FILE = "radar_state.json"
RIYADH = ZoneInfo("Asia/Riyadh")
NY = ZoneInfo("America/New_York")
def log(msg):
    print(f"[{datetime.now(RIYADH).strftime('%H:%M:%S')}] {msg}", flush=True)
INFO_LINE = True   # 📊 سطر معلومات تحت تنبيهات الدخول (معلومات بس — ما يغيّر الطريقة)
_HARAM_IND = ("bank", "insurance", "winer", "distill", "brewer", "gambling", "casino", "tobacco", "mortgage",
              "credit services", "adult", "reit—mortgage")
def info_line(sym):
    """📊 حجم ×N | متاح XM | VWAP | السوق 🟢/🔴 | 🕌 شرعي تقريبي"""
    day = str(datetime.now(NY).date())
    key = f"info_{sym}_{day}"
    if key not in _cache:
        try:
            inf = yf_mod().Ticker(sym).info or {}
        except Exception:
            inf = {}
        _cache[key] = inf
        _cache.setdefault(f"lname_{sym}", inf.get("longName") or inf.get("shortName") or "")
    inf = _cache[key]
    parts = []; rv_ = None
    try:
        d = yf_mod().Ticker(sym).history(period="1d", interval="1m", prepost=True, auto_adjust=False)
        v = d["Volume"].fillna(0)
        avg = inf.get("averageDailyVolume3Month") or inf.get("averageVolume") or 0
        if avg and v.sum() > 0:
            rv_ = v.sum() / avg
            parts.append(f"حجم ×{rv_:.1f}")
        if v.sum() > 0:
            tp = (d["High"] + d["Low"] + d["Close"]) / 3
            parts.append(f"VWAP {fp(float((tp * v).sum() / v.sum()))}")
    except Exception:
        pass
    fl = inf.get("floatShares")
    if fl:
        parts.append(f"متاح {fl / 1e6:.1f}M")
    mk = _cache.get("iwm")
    if not mk or time.time() - mk[0] > 300:
        try:
            fi = yf_mod().Ticker("IWM").fast_info
            ch = (float(fi["last_price"]) / float(fi["previous_close"]) - 1) * 100
            mk = (time.time(), ch); _cache["iwm"] = mk
        except Exception:
            mk = None
    if mk:
        parts.append(("السوق 🟢" if mk[1] > 0.3 else "السوق 🔴" if mk[1] < -0.3 else "السوق ⚪") + f" {mk[1]:+.1f}%")
    ind = (inf.get("industry") or "").lower()
    px_ = inf.get("currentPrice") or inf.get("regularMarketPrice") or 0
    debt = inf.get("totalDebt")
    mcap = max([x for x in (inf.get("marketCap"), px_ * (inf.get("sharesOutstanding") or 0),
                            px_ * (inf.get("impliedSharesOutstanding") or 0)) if x] or [0])
    if any(w in ind for w in _HARAM_IND):
        parts.append(f"⚠️ نشاط: {inf.get('industry')}")
    elif (inf.get("financialCurrency") or "USD") != (inf.get("currency") or "USD"):
        parts.append("🕌 ❓ تأكد من عوائد")          # القوائم المالية بعملة ثانية — الحسبة ما تصح
    elif debt is not None and mcap:
        r = debt / mcap * 100
        parts.append("🕌 شرعي تقريبي" if r < 30 else f"⚠️ الدين {r:.0f}% من القيمة")
    else:
        parts.append("🕌 ❓ ما عرفنا")
    # 💪 حكم بسيط: قوي / متوسط / ضعيف (طلب المستخدم — بدل الأرقام)
    fm = fl / 1e6 if fl else None
    pts = 0; why = []
    if rv_ is not None:
        if rv_ >= 5: pts += 2; why.append("تداول عالي")
        elif rv_ >= 2: pts += 1; why.append("تداول متوسط")
        else: why.append("تداول ضعيف")
    if fm is not None:
        if fm < 10: pts += 2; why.append("أسهم قليلة")
        elif fm < 30: pts += 1; why.append("أسهم متوسطة")
        else: why.append("أسهم كثيرة")
    if mk and mk[1] < -0.3:
        pts -= 1; why.append("السوق أحمر")
    verdict = ""
    if why:
        verdict = ("💪 السهم: قوي 🔥" if pts >= 3 else "💪 السهم: متوسط" if pts >= 1 else "💪 السهم: ضعيف ⚠️") + " — " + "، ".join(why)
    line = "📊 " + " | ".join(parts) if parts else ""
    return (verdict + "\n" + line).strip() if verdict else line
def yf_mod():
    import yfinance
    return yfinance
SUB1_HELD = {}         # 🔻 تحت 1$ انحفظت خارج السوق — تنرسل في قائمة 5:25 العصر
SUB1_LIST_AT = (9, 25)  # 9:25 نيويورك = 5:25 العصر الرياض
def _sub1_blocked(title):
    """تحت 1$ خارج وقت السوق الرسمي: عوائد ما تسمح — ما نرسل (طلب المستخدم 29/12)"""
    if title[:1] not in "🔻🧱⚡📰🚀🔨🟩":
        return False
    m_ = re.search(r"ادخل\s*([0-9]*\.?[0-9]+)", title)
    if not m_ or float(m_.group(1)) >= 1:
        return False
    n_ = datetime.now(NY); mm = n_.hour * 60 + n_.minute
    return not (570 <= mm < 960)
def latest_iex(syms):
    try:
        req = urllib.request.Request("https://data.alpaca.markets/v2/stocks/trades/latest?" + urllib.parse.urlencode({"symbols": ",".join(syms), "feed": "iex"}),
                                     headers={"APCA-API-KEY-ID": ALPACA_KEY, "APCA-API-SECRET-KEY": ALPACA_SECRET})
        with urllib.request.urlopen(req, timeout=15) as r:
            return {k: float(v["p"]) for k, v in json.loads(r.read().decode()).get("trades", {}).items()}
    except Exception as e:
        log(f"latest iex failed: {e}")
        return {}
def send_sub1_list():
    today_ = str(datetime.now(NY).date())
    rows = {k: v for k, v in SUB1_HELD.items() if v["day"] == today_}
    if not rows:
        return
    px = latest_iex(list(rows))
    L = []
    for sym, v in rows.items():
        p_ = px.get(sym)
        if p_ is None or p_ <= v["sl"] or p_ > v["l1"] * 1.10:
            continue                               # انكسر الوقف أو ارتد وطار — لا تلحقه
        L.append(f"{v['tag']} {sym} | الحين {fp(p_)} | ادخل {fp(v['l1'])} | أرخص {fp(v['cheap'])} | وقف {fp(v['sl'])} | 🎯 {fp(v['tg'][0])} | {fp(v['tg'][1])}")
    if L:
        send("🔔 تحت 1$ — حط أوامرك قبل الافتتاح", "نزلت لمنطقة الطلب في البري — أوامر محددة في عوائد، وفرق سنت واحد بس\n" + "\n".join(L), priority=4, tags=[])
def send(title, message, click=None, priority=4, tags=None, actions=None):
    if _sub1_blocked(title):
        log(f"تحت 1$ خارج السوق — ما انرسل: {title}")
        return
    if INFO_LINE and click and "tradingview" in click and title[:1] in "🔻🧱⚡📰🚀🔨🟩":
        try:
            _sy = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlparse(click).query).get("symbol", [""])[0]).split(":")[-1]
            il = info_line(_sy)
            if il:
                message = message + "\n" + il
        except Exception as e:
            log(f"info line failed: {e}")
    payload = {"topic": NTFY_TOPIC, "title": title, "message": message,
               "priority": priority, "tags": ["rotating_light"] if tags is None else tags}
    if click:
        payload["click"] = click
    if actions is None and click and "tradingview" in click:   # زرين: دراية + الشارت (طلب المستخدم)
        _sy = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlparse(click).query).get("symbol", [""])[0]).split(":")[-1]
        actions = [("عوائد", "shortcuts://run-shortcut?name=%D8%B9%D9%88%D8%A7%D8%A6%D8%AF&input=text&text=" + urllib.parse.quote(_sy)),
                   ("دراية", "derayah://"), ("تردينق فيو", click)]   # عوائد: الاختصار ينسخ الرمز ويفتح التطبيق
    if actions:                                    # أزرار ntfy (3 بالكثير) — كل زر يفتح شارت سهم
        payload["actions"] = [{"action": "view", "label": lb, "url": u, "clear": False} for lb, u in actions[:3]]
    log_alert(title, message)
    if title[:1] in "🔻🟢✅🧱📰🛒⚡🚀🔨🟩":
        log("ALERTBODY " + title + " ¦ " + message.replace("\n", " ¦ "))
    req = urllib.request.Request("https://ntfy.sh", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            log(f"ntfy {r.status}: {title}")
    except Exception as e:
        log(f"ntfy error: {e}")
LOG_KINDS = "🔻🟢✅🧱🧲✋💧🔚⚡🚀"
def log_alert(title, message):
    """📋 نسجّل كل تنبيه دخول عشان الملخص اليومي"""
    try:
        st = _cache.get("state_ref")
        t = title.strip()
        if not st or not t or t[0] not in LOG_KINDS or t.startswith("🧪") or "ملخص" in t:
            return
        if t.startswith("💧") and "خروج" in t:
            return
        m = re.search(r"\b([A-Z]{1,5})\b", t)
        if not m:
            return
        day = str(datetime.now(NY).date())
        lg = st["hunter"].setdefault("alog", {})
        for k in [k for k in lg if k != day]:
            del lg[k]
        lg.setdefault(day, []).append({"t": time.time(), "sym": m.group(1), "kind": t[0], "title": t, "msg": message})
    except Exception as e:
        log(f"log_alert: {e}")
def fp(p):
    return f"{p:,.2f}" if p >= 1 else f"{p:.4f}"
EXCH = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NAS": "NASDAQ", "NYQ": "NYSE",
        "ASE": "AMEX", "PCX": "AMEX", "BTS": "CBOE", "OQB": "OTC", "PNK": "OTC"}
_exch = {}
def remember(q):
    sh = q.get("sharesOutstanding") or q.get("floatShares")
    if sh and q.get("symbol"):
        _cache.setdefault("shares", {})[q["symbol"]] = float(sh)
    av = q.get("averageDailyVolume3Month")
    if av and q.get("symbol"):
        _cache.setdefault("avgvol", {})[q["symbol"]] = float(av)
    ex = EXCH.get(q.get("exchange", ""))
    if ex and q.get("symbol"):
        _exch[q["symbol"]] = ex
def chart(sym):
    full = f"{_exch[sym]}:{sym}" if sym in _exch else sym
    return f"https://www.tradingview.com/chart/?symbol={urllib.parse.quote(full)}&interval=15"
def session(now):
    et = now.astimezone(NY)
    if et.weekday() >= 5:
        return None
    m = et.hour * 60 + et.minute
    if 4 * 60 <= m < 9 * 60 + 30:
        return "بري ماركت"
    if 9 * 60 + 30 <= m < 16 * 60:
        return "السوق"
    if 16 * 60 <= m < 20 * 60:
        return "بعد الإغلاق"                         # بعد 12 الليل الرياض: ⚡ بس (طلب المستخدم 23/12)
    return None
_cache = {}
def universe(yf):
    if _cache.get("uni_t", 0) > time.time() - UNI_EVERY_SEC:
        return _cache["uni"]
    syms = set(BASE_LIST)
    for scr in SCREENS:
        try:
            for q in yf.screen(scr, count=100).get("quotes", []):
                remember(q)
                sym = q.get("symbol", "")
                price = q.get("regularMarketPrice") or 0
                mcap = q.get("marketCap") or 0
                if mcap > MAX_MCAP:
                    continue
                if sym and sym.isalpha() and MIN_PRICE <= price <= MAX_START_PRICE * 1.5:
                    syms.add(sym)
        except Exception as e:
            log(f"screen {scr} failed: {e}")
    _cache.update(uni_t=time.time(), uni=sorted(syms))
    return _cache["uni"]
def broad_list(yf):
    if _cache.get("broad_t", 0) > time.time() - 6 * 3600 and _cache.get("broad"):
        return _cache["broad"]
    bc = (_cache.get("state_ref") or {}).get("broad_c") or {}
    if bc.get("t", 0) > time.time() - 6 * 3600 and bc.get("l"):   # محفوظة من تشغيل سابق — ما نطلب ياهو
        _cache.update(broad_t=bc["t"], broad=bc["l"])
        return _cache["broad"]
    syms = []
    from yfinance import EquityQuery as Q
    base_q = [Q("eq", ["region", "us"]),
              Q("btwn", ["intradayprice", MIN_PRICE, MAX_START_PRICE * 1.2]),
              Q("gt", ["avgdailyvol3m", BROAD_MIN_AVG_VOL])]
    for q in (Q("and", base_q + [Q("lt", ["intradaymarketcap", MAX_MCAP])]), Q("and", base_q)):
        try:
            for offset in range(0, BROAD_MAX_STOCKS, 250):
                res = yf.screen(q, offset=offset, size=250, sortField="avgdailyvol3m", sortAsc=False)
                quotes = res.get("quotes", [])
                for x in quotes:
                    remember(x)
                syms += [x["symbol"] for x in quotes if x.get("symbol", "").isalpha()
                         and (x.get("marketCap") or 0) <= MAX_MCAP]
                if len(quotes) < 250:
                    break
        except Exception as e:
            log(f"broad list failed: {e}")
            yahoo_reset()
        if syms:
            break
    if syms:
        _cache.update(broad_t=time.time(), broad=sorted(set(syms)))
        if _cache.get("state_ref") is not None:
            _cache["state_ref"]["broad_c"] = {"t": _cache["broad_t"], "l": _cache["broad"]}
        log(f"broad list: {len(_cache['broad'])} stocks")
    return _cache.get("broad", [])
def fast_screen(yf, state):
    if _cache.get("fast_t", 0) > time.time() - FAST_EVERY_SEC:
        return
    _cache["fast_t"] = time.time()
    try:
        from yfinance import EquityQuery as Q
        q = Q("and", [Q("eq", ["region", "us"]),
                      Q("btwn", ["intradayprice", MIN_PRICE, MAX_START_PRICE * 1.5]),
                      Q("gt", ["percentchange", FAST_MIN_CHANGE]),
                      Q("gt", ["dayvolume", 50_000])])
        quotes = yf.screen(q, size=100, sortField="percentchange", sortAsc=False).get("quotes", [])
    except Exception as e:
        log(f"fast screen failed: {e} — نجدد مفتاح ياهو ونجرب ألباكا")
        yahoo_reset()
        quotes = []
    have = {x.get("symbol") for x in quotes}
    quotes += [x for x in alpaca_movers() if x["symbol"] not in have]   # ألباكا دايماً مع ياهو (ما نعتمد على ياهو لحاله)
    if not quotes:
        return
    added = 0
    for x in quotes:
        remember(x)
        sym = x.get("symbol", "")
        if sym.isalpha() and (x.get("marketCap") or 0) <= MAX_MCAP:
            added += sym not in state["hot"]
            state["hot"][sym] = time.time()
    if added:
        log(f"fast screen: {added} new movers")
def yahoo_reset():
    """ياهو يرفض بـ401 Invalid Crumb: نمسح الكوكي والمفتاح عشان يطلب جديد"""
    try:
        from yfinance.data import YfData
        yd = YfData()
        for a in ("_crumb", "_cookie"):
            if hasattr(yd, a):
                setattr(yd, a, None)
        if hasattr(yd, "_set_session"):
            try:
                import requests
                yd._set_session(requests.Session())
            except Exception:
                pass
    except Exception as e:
        log(f"yahoo reset failed: {e}")
def alpaca_movers():
    if not os.getenv("ALPACA_KEY"):
        return []
    try:
        req = urllib.request.Request("https://data.alpaca.markets/v1beta1/screener/stocks/movers?top=50",
                                     headers={"APCA-API-KEY-ID": os.getenv("ALPACA_KEY", ""),
                                              "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET", "")})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
        out = [{"symbol": g["symbol"]} for g in d.get("gainers", [])
               if MIN_PRICE <= float(g.get("price") or 0) <= MAX_START_PRICE * 1.5 and float(g.get("percent_change") or 0) > FAST_MIN_CHANGE]
        log(f"alpaca movers: {len(out)}")
        return out
    except Exception as e:
        log(f"alpaca movers failed: {e}")
        return []
def to_arabic(text):
    key = f"tr_{text}"
    if key in _cache:
        return _cache[key]
    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read().decode("utf-8"))
    def gtx():
        d = get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q="
                + urllib.parse.quote(text))
        return "".join(p[0] for p in d[0] if p and p[0])
    def chrome():
        d = get("https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=auto&tl=ar&q="
                + urllib.parse.quote(text))
        while isinstance(d, list):
            d = d[0]
        return d
    def mymemory():
        return get("https://api.mymemory.translated.net/get?langpair=en|ar&q="
                   + urllib.parse.quote(text[:450]))["responseData"]["translatedText"]
    for fn in (gtx, chrome, gtx, mymemory):
        try:
            out = (fn() or "").strip()
            if any("\u0600" <= ch <= "\u06ff" for ch in out):
                _cache[key] = out
                return out
        except Exception as e:
            log(f"translate {fn.__name__} failed: {e}")
        time.sleep(0.5)
    return text
ALPACA_KEY = os.getenv("ALPACA_KEY", "")
ALPACA_SECRET = os.getenv("ALPACA_SECRET", "")
def alpaca_news(symbols, minutes, limit=50):
    """أخبار Benzinga من Alpaca: [(sym_list, headline, ts)]"""
    if not ALPACA_KEY:
        return None
    try:
        start = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = {"start": start, "limit": limit, "sort": "desc"}
        if symbols:
            params["symbols"] = ",".join(symbols)
        q = urllib.parse.urlencode(params)
        req = urllib.request.Request("https://data.alpaca.markets/v1beta1/news?" + q,
                                     headers={"APCA-API-KEY-ID": ALPACA_KEY, "APCA-API-SECRET-KEY": ALPACA_SECRET})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8"))
        out = []
        for n in d.get("news", []):
            ts = datetime.fromisoformat(n["created_at"].replace("Z", "+00:00")).timestamp()
            out.append((n.get("symbols") or [], n.get("headline", ""), ts))
        return out
    except Exception as e:
        log(f"alpaca news failed: {e}")
        return None
def latest_news(yf, sym):
    items = alpaca_news([sym], 24 * 60, limit=1)
    if items:
        _, title, ts = items[0]
        if title:
            return to_arabic(title), (time.time() - ts) / 60
    return yahoo_news(yf, sym)
def yahoo_news(yf, sym):
    try:
        best = None
        for it in yf.Ticker(sym).news or []:
            c = it.get("content", it)
            title = c.get("title") or it.get("title")
            ts = None
            if c.get("pubDate"):
                ts = datetime.fromisoformat(c["pubDate"].replace("Z", "+00:00")).timestamp()
            elif it.get("providerPublishTime"):
                ts = float(it["providerPublishTime"])
            if title and ts and (best is None or ts > best[1]):
                best = (title, ts)
        if best and time.time() - best[1] <= 24 * 3600:
            return to_arabic(best[0]), (time.time() - best[1]) / 60
    except Exception as e:
        log(f"news {sym} failed: {e}")
    return None
def news_items(yf, sym):
    out = []
    try:
        for it in yf.Ticker(sym).news or []:
            c = it.get("content", it)
            title = c.get("title") or it.get("title")
            ts = None
            if c.get("pubDate"):
                ts = datetime.fromisoformat(c["pubDate"].replace("Z", "+00:00")).timestamp()
            elif it.get("providerPublishTime"):
                ts = float(it["providerPublishTime"])
            if title and ts:
                out.append((title, ts))
    except Exception as e:
        log(f"news {sym} failed: {e}")
    return sorted(out, key=lambda x: -x[1])
NEWS_MAX_PRICE = 5.0    # 📰 تحت 5$ مثل باقي التنبيهات (إحصائية 23/12)
def news_list(yf):
    """قائمة الأخبار: من 0.70$ إلى 10$ (أوسع من قائمة التنبيهات)"""
    if _cache.get("news_t", 0) > time.time() - 6 * 3600 and _cache.get("news_uni"):
        return _cache["news_uni"]
    syms = []
    try:
        from yfinance import EquityQuery as Q
        q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradayprice", MIN_PRICE, NEWS_MAX_PRICE]),
                      Q("gt", ["avgdailyvol3m", BROAD_MIN_AVG_VOL])])
        for offset in range(0, BROAD_MAX_STOCKS, 250):
            quotes = yf.screen(q, offset=offset, size=250, sortField="avgdailyvol3m", sortAsc=False).get("quotes", [])
            syms += [x["symbol"] for x in quotes if x.get("symbol", "").isalpha()]
            if len(quotes) < 250:
                break
    except Exception as e:
        log(f"news list failed: {e}")
    if syms:
        _cache.update(news_t=time.time(), news_uni=sorted(set(syms)))
        log(f"news list: {len(_cache['news_uni'])} stocks")
    return _cache.get("news_uni", [])
NEWS_POS = [("fda approv", "موافقة FDA"), ("fda clear", "موافقة FDA"), ("approval", "موافقة"), ("breakthrough therapy", "تصنيف FDA"),
            ("fast track", "تصنيف FDA"), ("orphan drug", "تصنيف FDA"), ("primary endpoint", "نتايج تجربة"),
            ("positive topline", "نتايج تجربة"), ("positive results", "نتايج إيجابية"), ("positive data", "نتايج إيجابية"),
            ("statistically significant", "نتايج تجربة"), ("to be acquired", "استحواذ"), ("acquisition", "استحواذ"),
            ("acquire", "استحواذ"), ("merger", "اندماج"), ("buyout", "استحواذ"), ("tender offer", "عرض شراء"),
            ("definitive agreement", "اتفاقية نهائية"), ("partnership", "شراكة"), ("collaboration", "تعاون"),
            ("license agreement", "ترخيص"), ("licensing", "ترخيص"), ("contract", "عقد"), ("awarded", "عقد"),
            ("purchase order", "طلبية"), ("record revenue", "إيرادات قياسية"), ("uplist", "انتقال لسوق أكبر"),
            ("buyback", "إعادة شراء أسهم"), ("repurchase", "إعادة شراء أسهم"), ("patent", "براءة اختراع"),
            ("treasury", "خزينة كريبتو"), ("bitcoin", "بيتكوين"), ("strategic alternatives", "بدائل استراتيجية"),
            ("beats", "نتايج فوق التوقعات"), ("raises guidance", "رفع التوقعات")]
NEWS_NEG = [("offering", "طرح أسهم (تخفيف)"), ("private placement", "طرح خاص (تخفيف)"), ("registered direct", "طرح أسهم (تخفيف)"),
            ("at-the-market", "طرح أسهم (تخفيف)"), ("warrant", "ضمانات (تخفيف)"), ("reverse stock split", "تقسيم عكسي"),
            ("reverse split", "تقسيم عكسي"), ("delist", "شطب"), ("bankruptcy", "إفلاس"), ("chapter 11", "إفلاس"),
            ("going concern", "خطر استمرار"), ("complete response letter", "رفض FDA"), ("did not meet", "فشل تجربة"),
            ("failed", "فشل"), ("halt", "إيقاف تداول"), ("investigation", "تحقيق"), ("recall", "سحب منتج")]
NEWS_SKIP = ["to present", "conference", "webinar", "fireside", "annual meeting", "appoint", "joins", "names ",
             "investor day", "to report", "to host", "schedule", "dividend", "stocks to watch", "movers", "top gainers",
             "why ", "shares are trading", "midday", "premarket", "pre-market", "here's", "what's going on"]
def news_impact(title, n_syms):
    """📰 بس الأخبار اللي ممكن تحرّك السهم — يرجع (إيجابي/سلبي، النوع) أو None"""
    t = title.lower()
    if n_syms > 3 or any(k in t for k in NEWS_SKIP):
        return None                                # خبر عام لأسهم كثيرة، أو روتيني
    for k, lb in NEWS_NEG:
        if k in t:
            return ("🔴", lb)
    for k, lb in NEWS_POS:
        if k in t:
            return ("🟢", lb)
    return None
def news_levels(yf, sym):
    """📍 منطقة الطلب وطرف الذيل المتوقع للخبر الإيجابي (طلب المستخدم)"""
    try:
        d = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d = d.dropna(subset=["Close"])
        if d.empty:
            return []
        et = d.index.tz_convert(NY)
        td = d[et.date == et[-1].date()]
        p = float(td["Close"].iloc[-1]); hi = float(td["High"].max())
        lo_b = float(td.loc[:td["High"].idxmax(), "Low"].min())
        rng = hi - lo_b
        if rng < hi * 0.04:                         # ما فيه طلعة واضحة اليوم ← الدعم = قاع اليوم
            lo = float(td["Low"].min())
            w1, w2 = lo * 1.02, lo
            stop = lo * 0.95
            t1, t2, t3 = hi, hi * 1.08, hi * 1.15
            zl = f"🟢 منطقة الطلب (قاع اليوم): {fp(w2)} - {fp(w1)}"
        else:
            w1, w2 = hi - rng * 0.382, hi - rng * 0.5     # إحصائية الذيل 38.2%–50%
            stop = max((hi - rng * 0.618) * 0.995, w1 * (1 - MAX_STOP / 100))
            t1, t2, t3 = hi, hi + rng * 0.272, hi + rng * 0.618
            zl = f"🟢 منطقة الطلب: {fp(hi - rng * 0.618)} - {fp(hi - rng * 0.382)} (طلعة اليوم {fp(lo_b)} ← {fp(hi)})"
        avg = w1                                    # دخول واحد عند الأمر الأول
        pct = lambda x: f"{(x / avg - 1) * 100:+.0f}%"
        if COMPACT:
            return {"entry": w1, "cheap": max(w2, w1 * 0.96), "stop": stop, "tg": (t1, t2, t3)}
        return [
            "",
            f"💵 السعر الحين {fp(p)} | قمة اليوم {fp(hi)}",
            zl,
            f"📍 طرف الذيل المتوقع: {fp(w2)} - {fp(w1)}",
            f"🛒 الدخول: أمر محدد (Limit) {fp(w1)}",
            f"🛑 الوقف: {fp(stop)} ({(stop / avg - 1) * 100:.0f}%)",
            f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
            "💡 لا تطارده لو طار مع الخبر — حط أمرك تحت وانتظر الذيل",
        ]
    except Exception as e:
        log(f"news_levels {sym}: {e}")
        return []
_NAME_GENERIC = {"inc", "corp", "corporation", "company", "group", "holdings", "holding", "limited", "ltd", "plc",
                 "the", "and", "of", "american", "international", "global", "services", "technologies", "technology",
                 "therapeutics", "pharmaceuticals", "pharma", "biotherapeutics", "sciences", "systems", "solutions",
                 "energy", "capital", "partners", "industries", "enterprises", "acquisition", "co", "sa", "nv", "ag"}
def news_is_ours(yf, sym, title):
    """📰 الخبر لازم يكون عن نفس الشركة صاحبة الرمز (طلب المستخدم: AMS اللندنية ≠ AMS الأمريكية)"""
    t = title.lower()
    if re.search(r"(nasdaq|nyse|amex|otc)[^)\]]{0,20}\b" + re.escape(sym.lower()) + r"\b", t):
        return True
    key = f"lname_{sym}"
    if key not in _cache:
        try:
            inf = yf.Ticker(sym).info
            _cache[key] = (inf.get("longName") or inf.get("shortName") or "")
        except Exception:
            _cache[key] = ""
    name = _cache[key]
    if not name:
        return True                                 # ما عرفنا الاسم — لا نمنع
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) >= 3 and w not in _NAME_GENERIC]
    return not words or any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in words)
_DONE_RX = re.compile(r"\b(complete[sd]?|completion|closes|closed|closing of|finali[sz]e[sd]?)\b", re.I)
NEWS_CONFIRM = True      # 📰 يرسل بس إذا السهم طلع +5% بعد الخبر (إحصائية 23/12: 71% من الأخبار ما حركت السهم)
NEWS_CONFIRM_UP = 5.0
NEWS_CONFIRM_MIN = 30    # ننتظر لين 30 دقيقة من نزول الخبر
def news_confirm(yf, state):
    pend = state.setdefault("news_pend", {})
    sent = 0
    for sym, rec in list(pend.items()):
        age = (time.time() - rec["ts"]) / 60
        if age > NEWS_CONFIRM_MIN:
            with _lock:
                pend.pop(sym, None)
            log(f"📰 {sym} الخبر ما حرّك السهم خلال {NEWS_CONFIRM_MIN} دقيقة — ما أرسلناه")
            continue
        try:
            d = yf.Ticker(sym).history(period="1d", interval="1m", prepost=True, auto_adjust=False)
            d.index = d.index.tz_convert("UTC")
        except Exception:
            continue
        if d is None or len(d) < 3:
            continue
        t_pub = pd.Timestamp(rec["ts"], unit="s", tz="UTC")
        pre, post = d[d.index <= t_pub], d[d.index > t_pub]
        if post.empty:
            continue
        p0 = float(pre["Close"].iloc[-1]) if len(pre) else float(post["Open"].iloc[0])
        cur = float(post["Close"].iloc[-1])
        if p0 <= 0 or cur < p0 * (1 + NEWS_CONFIRM_UP / 100) or cur > NEWS_MAX_PRICE:
            continue
        m = datetime.now(NY).hour * 60 + datetime.now(NY).minute
        if 570 <= m < 960 and len(pre) >= 10:          # وقت السوق: لازم تداول قوي بعد الخبر
            vb = float(pre["Volume"].iloc[-30:].mean() or 0)
            if vb > 0 and float(post["Volume"].mean()) < 3 * vb:
                continue
        with _lock:
            pend.pop(sym, None)
        lv = news_levels(yf, sym)
        head = to_arabic(rec["title"]); head = head if len(head) <= 90 else head[:88] + "…"
        mv = f"🚀 تحرك {(cur / p0 - 1) * 100:+.0f}% بعد الخبر (من {fp(p0)} إلى {fp(cur)}) خلال {age:.0f} دقيقة"
        if isinstance(lv, dict):
            _, b_ = compact(sym, f"خبر: {rec['type']}", lv["entry"], lv["cheap"], lv["stop"], lv["tg"])
            t_ = f"📰 {sym} — {rec['type']} | ادخل {fp(lv['entry'])}"
            b_ = f"📰 {head}\n{mv}\n" + b_
        else:
            t_, b_ = f"📰 {sym} خبر: {rec['type']}", f"📰 {head}\n{mv}"
        send(t_, b_, click=chart(sym), priority=4, tags=[])
        sent += 1
    return sent
def news_loop(yf, state, stop_at):
    while time.time() < stop_at:
        t0 = time.time()
        if session_name() == "بعد الإغلاق" or only_win():   # بعد 12 الليل أو يوم الإشارات الرابحة: الأخبار توقف
            time.sleep(60)
            continue
        with _lock:
            watch = set(state["watch"])
            syms = list(dict.fromkeys(list(state["watch"]) + list(state["hot"])))[:200]
        found = []                                   # (sym, title, ts)
        uni = set(_cache.get("broad") or []) | set(news_list(yf))
        if ALPACA_KEY and uni:
            # 📰 كل أخبار السوق (بدون تحديد أسهم) ونفلتر على أسهمنا تحت السعر المحدد
            items = alpaca_news(None, NEWS_MAX_AGE_MIN, limit=50)
            if items is not None:
                for ss, title, ts in items:
                    for sym in ss:
                        if sym in uni:
                            found.append((sym, title, ts, len(ss)))
        if ALPACA_KEY and not uni:
            for i in range(0, len(syms), 50):
                items = alpaca_news(syms[i:i + 50], NEWS_MAX_AGE_MIN)
                if items is None:
                    found = None
                    break
                for ss, title, ts in items:
                    for sym in ss:
                        if sym in syms[i:i + 50]:
                            found.append((sym, title, ts, len(ss)))
        if not ALPACA_KEY or found is None:          # احتياط: أخبار ياهو
            found = []
            for sym in syms[:80]:
                for title, ts in news_items(yf, sym):
                    if (time.time() - ts) / 60 > NEWS_MAX_AGE_MIN:
                        break
                    found.append((sym, title, ts, 1))
        sent = 0
        for sym, title, ts, nss in found:
            age = (time.time() - ts) / 60
            if age > NEWS_MAX_AGE_MIN or not title:
                continue
            key = f"{sym}|{title}"
            with _lock:
                if key in state["news_seen"]:
                    continue
                state["news_seen"][key] = time.time()
            imp = news_impact(title, nss)
            if not imp:
                continue                               # خبر ما يحرّك السهم — ما نرسله
            if imp[1] in ("استحواذ", "اندماج", "عرض شراء") and _DONE_RX.search(title):
                log(f"📰 {sym} تجاهلنا: اكتمال صفقة قديمة — {title[:60]}")
                continue                               # اكتمال صفقة معلنة من قبل — ما يحرّك
            if not news_is_ours(yf, sym, title):
                log(f"📰 {sym} تجاهلنا: الخبر عن شركة ثانية — {title[:60]}")
                continue
            if imp[0] == "🔴" and NEG_BLOCK:
                with _lock:
                    state.setdefault("neg", {})[sym] = str(datetime.now(NY).date())
                log(f"📰🔴 {sym} خبر سلبي ({imp[1]}) — منعنا تنبيهات الدخول عليه اليوم")
                continue
            find_exchange(yf, sym)
            if NEWS_CONFIRM:                           # ننتظر السهم يتحرك فعلاً بعد الخبر قبل ما نرسل
                with _lock:
                    state.setdefault("news_pend", {})[sym] = {"ts": ts, "title": title, "type": imp[1]}
                log(f"📰 {sym} خبر ({imp[1]}) — ننتظر السهم يتحرك +{NEWS_CONFIRM_UP:.0f}%")
                continue
            if COMPACT:
                lv = news_levels(yf, sym)
                head = to_arabic(title)
                head = head if len(head) <= 90 else head[:88] + "…"
                if isinstance(lv, dict):
                    _, b_ = compact(sym, f"خبر: {imp[1]}", lv["entry"], lv["cheap"], lv["stop"], lv["tg"])
                    t_ = f"📰 {sym} — {imp[1]} | ادخل {fp(lv['entry'])}"
                    b_ = f"📰 {head}\n" + b_                 # الخبر أول شي (طلب المستخدم)
                else:
                    t_, b_ = f"📰 {sym} خبر: {imp[1]}", f"📰 {head}\n{datetime.now(RIYADH).strftime('%H:%M')}"
                send(t_, b_, click=chart(sym), priority=4, tags=[])
                sent += 1
                continue
            lines = [
                f"{imp[0]} {imp[1]}",
                f"📰 {to_arabic(title)}",
            ] + news_levels(yf, sym) + [
                "",
                f"🕒 نزل قبل {age:.0f} دقيقة" + (" — 👀 السهم في قائمة المراقبة" if sym in watch else ""),
                f"⏰ {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
            ]
            send(f"📰 {imp[0]} خبر مؤثر — {sym} ({imp[1]})", "\n".join(lines), click=chart(sym), priority=4, tags=["newspaper"])
            sent += 1
        sent += news_confirm(yf, state)
        with _lock:
            for k, t in list(state["news_seen"].items()):
                if time.time() - t > 2 * 86400:
                    del state["news_seen"][k]
        if sent:
            log(f"📰 {sent} خبر جديد")
        time.sleep(max(10, NEWS_EVERY_SEC - (time.time() - t0)))
def news_line(news):
    if not news:
        return "📰 بدون خبر"
    age = f"قبل {news[1]:.0f} دقيقة" if news[1] < 120 else f"قبل {news[1] / 60:.0f} ساعة"
    return f"📰 خبر {age}: {news[0][:150]}"
def session_name():
    return session(datetime.now(timezone.utc)) or ""
def find_exchange(yf, sym):
    if sym in _exch:
        return
    try:
        remember({"symbol": sym, "exchange": yf.Ticker(sym).fast_info.get("exchange", "")})
    except Exception:
        pass
def rma(x, n):
    return x.ewm(alpha=1 / n, adjust=False).mean()
def atr(d, n):
    pc = d["Close"].shift()
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - pc).abs(), (d["Low"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = d["High"].iloc[0] - d["Low"].iloc[0]
    return rma(tr, n)
def rsi(c, n=14):
    ch = c.diff()
    up, dn = rma(ch.clip(lower=0), n), rma((-ch).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, 1e-12))
def bars_since(cond):
    out, last = [], None
    for i, v in enumerate(cond.values):
        if v:
            last = i
        out.append(i - last if last is not None else 999)
    return pd.Series(out, index=cond.index)
def to_bars(d1):
    d1 = d1.dropna(subset=["Open", "High", "Low", "Close"])
    d1.index = d1.index.tz_convert("UTC")
    return d1, d1.resample(f"{BAR_MIN}min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
def pine_signals(d):
    o, h, l, c = d["Open"], d["High"], d["Low"], d["Close"]
    v = d["Volume"].fillna(0)
    a = atr(d, 14)
    e9 = c.ewm(span=9, adjust=False).mean()
    e20 = c.ewm(span=20, adjust=False).mean()
    e50 = c.ewm(span=50, adjust=False).mean()
    r = rsi(c)
    va = v.rolling(20).mean()
    rg = (h - l).clip(lower=1e-4)
    bw = 2 * c.rolling(20).std(ddof=0)
    sqb = bars_since(bw < 1.5 * atr(d, 20))
    hh = h.rolling(20).max().shift()
    pa = a.shift().fillna(0)
    pe20 = e20.shift().fillna(0)
    en = ((c > hh) & (v > va * VOL_X) & (rg > pa * 1.3) & ((c - l) / rg >= 0.7) & (c > e50) & (e20 > e50)
          & ((o - pe20) <= MAX_EXT * pa) & (r > 55) & (r < RSI_MAX)
          & ((sqb <= SQ_BARS) if USE_SQ else True)).fillna(False)
    uw = h - pd.concat([o, c], axis=1).max(axis=1)
    ds = (((uw >= rg / 2) & (v > va * 1.5)).astype(int) + ((c < o) & (v > va * VOL_X)).astype(int)
          + ((r.shift() > 75) & (r < r.shift())).astype(int) + (c < e9).astype(int))
    p, tr, ep, rk, hit, L = False, None, None, None, 0, False
    for i in range(len(d)):
        L = False
        if p:
            if h.iloc[i] >= ep + 2 * rk:
                hit = 2
            elif h.iloc[i] >= ep + rk and hit < 1:
                hit = 1
            if hit > 0:
                tr = max(tr, ep)
            if c.iloc[i] < tr or c.iloc[i] < e20.iloc[i] or ds.iloc[i] >= 2:
                p = False
            else:
                tr = max(tr, h.iloc[i] - a.iloc[i] * STOP_ATR)
        elif en.iloc[i]:
            L = True
            p, hit = True, 0
            ep, rk = float(c.iloc[i]), float(a.iloc[i]) * STOP_ATR
            tr = ep - rk
    return L, float(r.iloc[-1]), float(v.iloc[-1] / va.iloc[-1]) if va.iloc[-1] > 0 else 0.0
def analyze(d1, now):
    d1, d = to_bars(d1)
    if len(d) < 60 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=2):
        return []
    out = []
    # 🧲 تجميع مضارب
    win = d1[d1.index > d1.index[-1] - pd.Timedelta(minutes=ABS_WINDOW_MIN)]
    if len(win) >= 20:
        w_hi, w_lo = float(win["High"].max()), float(win["Low"].min())
        vol = win["Volume"].fillna(0)
        med = float(vol[vol > 0].median()) if (vol > 0).any() else 0
        if w_lo > 0 and med > 0 and (w_hi / w_lo - 1) * 100 <= ABS_MAX_RANGE:
            bar_rg = (win["High"] / win["Low"] - 1) * 100
            dol = win["Close"] * vol
            burst = (vol >= med * ABS_BURST_X) & (dol >= ABS_BURST_DOLLARS) & (bar_rg <= ABS_BAR_RANGE)
            nb = int(burst.sum())
            if nb >= ABS_MIN_BURSTS:
                last_b = win.index[burst.values][-1]
                tot = float(dol[burst].sum())
                c_now = float(win["Close"].iloc[-1])
                if (tot >= ABS_TOTAL_DOLLARS and (d1.index[-1] - last_b).total_seconds() <= ABS_LAST_MIN * 60
                        and MIN_PRICE <= c_now < MAX_PRICE):
                    out.append(("absorb", {"price": c_now, "lo": w_lo, "hi": w_hi, "n": nb, "dollars": tot,
                                           "ago": int((d1.index[-1] - last_b).total_seconds() / 60),
                                           "mx": float((vol[burst] / med).max()), "bar": 0}))
    # ⚡ سهم انفجر
    c_now = float(d1["Close"].iloc[-1])
    last15 = d1[d1.index > d1.index[-1] - pd.Timedelta(minutes=15)]
    lo15 = float(last15["Low"].min())
    mv15 = (c_now / lo15 - 1) * 100 if lo15 > 0 else 0
    ny_dates = d1.index.tz_convert(NY).date
    prev = d1[ny_dates < now.astimezone(NY).date()]
    prev_close = float(prev["Close"].iloc[-1]) if len(prev) else 0
    chg = (c_now / prev_close - 1) * 100 if prev_close > 0 else 0
    dollars15 = float((last15["Close"] * last15["Volume"].fillna(0)).sum())
    active = dollars15 >= BOOM_MIN_DOLLARS or (dollars15 == 0 and len(last15) >= 10)
    if (mv15 >= BOOM_15M or chg >= BOOM_DAY) and active and MIN_PRICE <= c_now < MAX_PRICE:
        out.append(("boom", {"price": c_now, "mv15": mv15, "chg": chg, "lo15": lo15,
                             "hi": float(d1["High"][ny_dates == now.astimezone(NY).date()].max()),
                             "dollars": dollars15, "bar": 0}))
    bar_start = d.index[-1].to_pydatetime()
    elapsed = (now - bar_start).total_seconds()
    live = elapsed < BAR_MIN * 60
    closed = d.iloc[:-1] if live else d
    # 🟡 إشارة المؤشر على آخر شمعة مسكّرة
    if len(closed) >= 60 and (now - closed.index[-1].to_pydatetime()).total_seconds() <= BAR_MIN * 60 * 2:
        L, r_last, vx = pine_signals(closed)
        c_last = float(closed["Close"].iloc[-1])
        dollars = c_last * float(closed["Volume"].iloc[-1])
        if L and MIN_PRICE <= c_last < MAX_PRICE and dollars >= WATCH_MIN_DOLLARS:
            base = closed.iloc[-1 - BASE_N:-1]
            out.append(("watch", {"price": c_last, "lo": float(base["Low"].min()), "hi": float(base["High"].max()),
                                  "rsi": r_last, "volx": vx, "bar": int(closed.index[-1].timestamp())}))
    # 🪤 Spring: شموع خضراء ورا بعض بنفس المستوى (الشموع المسكّرة)
    closed_bars = d.iloc[:-1] if (now - d.index[-1].to_pydatetime()).total_seconds() < BAR_MIN * 60 else d
    if len(closed_bars) >= 10:
        k, greens, reds, cmx, cmn = 0, 0, 0, 0.0, float("inf")
        for i in range(len(closed_bars) - 1, -1, -1):
            r = closed_bars.iloc[i]
            c_, o_ = float(r["Close"]), float(r["Open"])
            nmx, nmn = max(cmx, c_), min(cmn, c_)
            if nmn <= 0 or (nmx / nmn - 1) * 100 > SPRING_LEVEL:
                break                                   # طلع عن نفس المستوى
            if c_ < o_:
                if reds + 1 > SPRING_MAX_REDS:
                    break
                reds += 1
            elif c_ > o_:
                greens += 1
            k, cmx, cmn = k + 1, nmx, nmn
        if greens >= SPRING_GREENS:
            g_bars = closed_bars.iloc[-k:]
            cmax, cmin = float(g_bars["Close"].max()), float(g_bars["Close"].min())
            dollars = float((g_bars["Close"] * g_bars["Volume"].fillna(0)).sum())
            c_now = float(closed_bars["Close"].iloc[-1])
            pre = closed_bars.iloc[max(0, len(closed_bars) - k - SPRING_PRE_BARS):len(closed_bars) - k]
            lvl = float(g_bars["Close"].mean())
            pre_dev = (max(abs(float(pre["Close"].max()) / lvl - 1), abs(float(pre["Close"].min()) / lvl - 1)) * 100
                       if len(pre) >= 10 and lvl > 0 else 99)
            if (cmin > 0 and (cmax / cmin - 1) * 100 <= SPRING_LEVEL and dollars >= SPRING_MIN_DOLLARS
                    and pre_dev <= SPRING_PRE_MAX
                    and MIN_PRICE <= c_now < MAX_PRICE):
                out.append(("spring", {"price": c_now, "greens": greens, "reds": reds, "g_lo": float(g_bars["Low"].min()),
                                       "g_hi": float(g_bars["High"].max()),
                                       "dollars": dollars, "mid": c_now, "flat": True,
                                       "bar": int(closed_bars.index[-1].timestamp())}))
    # 🟡 تجميع ضيق: آخر ساعة داخل 3% والسعر يضغط على السقف
    cb = d.iloc[:-1] if live else d
    if len(cb) > TIGHT_BARS:
        tb = cb.iloc[-TIGHT_BARS:]
        t_hi, t_lo = float(tb["High"].max()), float(tb["Low"].min())
        t_c = float(tb["Close"].iloc[-1])
        mins = d1[(d1.index >= tb.index[0]) & (d1.index < tb.index[-1] + pd.Timedelta(minutes=BAR_MIN))]
        t_dol = float((mins["Close"] * mins["Volume"].fillna(0)).sum())
        if (t_lo > 0 and (t_hi / t_lo - 1) * 100 <= TIGHT_MAX and t_hi > t_lo
                and (t_c - t_lo) / (t_hi - t_lo) >= TIGHT_TOP and len(mins) >= TIGHT_MIN_ACT
                and (t_dol >= TIGHT_MIN_DOLLARS or t_dol == 0) and MIN_PRICE <= t_c < MAX_PRICE):
            out.append(("tight", {"price": t_c, "hi": t_hi, "lo": t_lo, "mid": (t_hi + t_lo) / 2, "act": len(mins),
                                  "dollars": t_dol, "bar": int(tb.index[-1].timestamp())}))
    # 🚀 الشمعة الحالية وهي تتكوّن
    if live and elapsed >= MIN_BAR_SEC:
        base = d.iloc[-1 - BASE_N:-1]
        b_hi, b_lo = float(base["High"].max()), float(base["Low"].min())
        width = (b_hi / b_lo - 1) * 100 if b_lo > 0 else 999
        cl = base["Close"].values.astype(float)
        x = np.arange(len(cl))
        slope = np.polyfit(x, cl, 1)[0] if len(cl) > 2 else 0.0
        trend = slope * (len(cl) - 1) / max(cl.mean(), 1e-9) * 100          # الاتجاه داخل التجميع %
        before = d.iloc[max(0, len(d) - 1 - 2 * BASE_N):-1 - BASE_N]
        fell = ((float(before["Close"].mean()) / float(cl.mean()) - 1) * 100) if len(before) >= 5 else 0.0
        sideways = abs(trend) <= max(FLAT_MAX, width / 3) and fell <= max(FALL_MAX, width)
        lv = d.iloc[-1]
        o, h, l, c, v = (float(lv[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
        # 📦 صندوق التجميع: نرجع من الشمعة اللي قبل الحالية طالما السعر داخل 3%
        bx_hi, bx_lo, nbx = 0.0, float("inf"), 0
        for i in range(len(d) - 2, -1, -1):
            hh_, ll_ = max(bx_hi, float(d["High"].iloc[i])), min(bx_lo, float(d["Low"].iloc[i]))
            if ll_ <= 0 or (hh_ / ll_ - 1) * 100 > BOX_MAX:
                break
            bx_hi, bx_lo, nbx = hh_, ll_, nbx + 1
        box = {"ok": False}
        if nbx >= BOX_MIN_BARS:
            bxd = d.iloc[len(d) - 1 - nbx:len(d) - 1]
            prv = d.iloc[max(0, len(d) - 1 - 2 * nbx):len(d) - 1 - nbx]
            bv = float(bxd["Volume"].mean())
            pv_ = float(prv["Volume"].mean()) if len(prv) >= 5 else 0.0
            avg_rg = float((bxd["High"] - bxd["Low"]).mean())
            small = avg_rg <= (bx_hi - bx_lo) * BOX_SMALL + 1e-9
            dry = pv_ <= 0 or bv <= pv_ * BOX_DRY
            box = {"ok": small and dry, "hi": bx_hi, "lo": bx_lo, "n": nbx, "bv": bv}
        box["act"] = int((d1.index >= d.index[-1]).sum())
        bb = None                       # ألغينا شرط التجميع — زخم فقط
        if bb:
            out.append(("move", bb))
        vol = d["Volume"].iloc[:-1]
        ref = float(vol.iloc[-20:].mean())
        if ref <= 0:                     # ياهو يعطي حجم صفر في البريماركت: نقارن بآخر شموع فيها حجم
            nz = vol[vol > 0].iloc[-100:]
            ref = float(nz.mean()) if len(nz) else 0
        pa = float(atr(d.iloc[:-1], 14).iloc[-1])
        rg = max(h - l, 1e-4)
        pv = v * BAR_MIN * 60 / elapsed
        shape_ok = (b_lo > 0 and c >= b_hi * (1 + BREAK_MIN / 100)
                    and (c / o - 1) * 100 >= MOVE_MIN_UP and rg > pa * 1.3 and (c - l) / rg >= 0.7
                    and MIN_PRICE <= c < MAX_PRICE)
        vol_ok = ref > 0 and v > 0 and pv >= ref * MOVE_VOL_X and pv * c >= MOVE_MIN_DOLLARS
        ext_ok = False
        act = 0
        if shape_ok and not vol_ok and v == 0:
            # بريماركت/بعد الإغلاق: ياهو ما يعطي حجم، نقيس نشاط التداول (عدد الدقايق اللي فيها صفقات)
            t_end = d1.index[-1]
            act = int((d1.index > t_end - pd.Timedelta(minutes=6)).sum())
            base_mins = d1[(d1.index >= base.index[0]) & (d1.index < d.index[-1])]
            act_base = len(base_mins) / max(len(base) * BAR_MIN / 6, 1)
            # سهم نشط أصلاً (يتداول كل دقيقة): النشاط ما يكشف شي، نعتمد على قوة الشمعة والكسر
            busy_ok = act_base >= 4 and (c / o - 1) * 100 >= MOVE_MIN_UP
            ext_ok = act >= EXT_ACT_BARS and (c / o - 1) * 100 >= EXT_MIN_MOVE   # تداول متواصل + شمعة قوية
        money_ok = (b_lo > 0 and c > o and c <= b_hi and ref > 0
                    and v > 0 and pv >= ref * MONEY_VOL_X and pv * c >= MONEY_MIN_DOLLARS and MIN_PRICE <= c < MAX_PRICE)
        if money_ok:
            out.append(("money", {"price": c, "hi": b_hi, "lo": b_lo, "volx": pv / ref, "dollars": pv * c,
                                  "flat": sideways and width <= BASE_MAX_W, "mid": float(cl.mean()),
                                  "sec": int(elapsed), "bar": int(bar_start.timestamp())}))
        if shape_ok and (vol_ok or ext_ok) and not bb:
            stop = b_lo * 0.99
            risk = c - stop
            today = d1[d1.index.tz_convert(NY).date == now.astimezone(NY).date()]
            pre = today[today.index < d.index[-1]]
            out.append(("move", {"price": c, "open": o, "hi": b_hi, "lo": b_lo, "stop": stop,
                                 "pre_hi": float(pre["High"].max()) if len(pre) else 0.0, "o_live": o,
                                 "flat": sideways and width <= BASE_MAX_W, "mid": float(cl.mean()),
                                 "t1": c + risk, "t2": c + 2 * risk, "t3": c + 3 * risk,
                                 "volx": pv / ref if vol_ok else 0, "act": act, "ext": not vol_ok,
                                 "sec": int(elapsed), "bar": int(bar_start.timestamp())}))
    return out
def box_break(d, now, box):
    """🚀 أول شمعة خضراء تطلع فوق صندوق التجميع بسيولة ضخمة"""
    if not box.get("ok"):
        return None
    lv = d.iloc[-1]
    o, h, l, c, v = (float(lv[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
    elapsed = (now - d.index[-1].to_pydatetime()).total_seconds()
    if elapsed < MIN_BAR_SEC or elapsed >= BAR_MIN * 60:
        return None
    pv = v * BAR_MIN * 60 / elapsed
    rg = max(h - l, 1e-6)
    shape = c > o and (c - l) / rg >= 0.6 and MIN_PRICE <= c < MAX_PRICE
    vol_ok = box["bv"] > 0 and v > 0 and pv >= box["bv"] * BOX_BREAK_X and pv * c >= MOVE_MIN_DOLLARS
    # ياهو ما يعطي حجم البريماركت/بعد الإغلاق: نعتمد على قوة الاختراق ونشاط الصفقات
    ext = (v <= 0 and c > box["hi"] * (1 + BOX_EXT_UP / 100) and (c / o - 1) * 100 >= BOX_EXT_UP
           and box.get("act", 0) >= int(elapsed // 60) + 1)
    if shape and c > box["hi"] * 1.005 and (vol_ok or ext):
        stop = box["lo"] * 0.99
        risk = c - stop
        return {"price": c, "open": o, "hi": box["hi"], "lo": box["lo"], "stop": stop, "box_n": box["n"],
                "t1": c + risk, "t2": c + 2 * risk, "t3": c + 3 * risk,
                "volx": pv / box["bv"] if vol_ok else 0, "act": box.get("act", 0), "ext": not vol_ok,
                "sec": int(elapsed), "bar": int(d.index[-1].timestamp()), "box": True, "flat": True,
                "mid": (box["hi"] + box["lo"]) / 2}
    return None
def alert_watch(sym, s, news):
    lines = [
        f"📦 التجميع: {fp(s['lo'])} — {fp(s['hi'])}",
        f"💰 السعر: {fp(s['price'])}",
        f"📊 الحجم {s['volx']:.1f}× | RSI {s['rsi']:.0f}",
        news_line(news),
        "",
        "👀 مو دخول — إذا بدأ الانفجار يجيك 🚀",
    ]
    send(f"🟡 انتبه {sym} — سيولة دخلت التجميع", "\n".join(lines), click=chart(sym), priority=4, tags=["eyes"])
def alert_spring(sym, s, news):
    p = s["price"]
    pct = lambda x: (x / p - 1) * 100
    lines = [
        base_span(s),
        f"🟩 {s['greens']} شموع خضراء بنفس المستوى" + (f" (وبينها {s['reds']} حمراء)" if s.get("reds") else " ورا بعض")
        + f" — ~{s['dollars'] / 1000:.0f} ألف دولار",
        f"💰 الدخول: {fp(p)}",
        f"🥇 هدف 1: {fp(s['t1'])} ({pct(s['t1']):+.1f}%)",
        f"🥈 هدف 2: {fp(s['t2'])} ({pct(s['t2']):+.1f}%)",
        f"🛑 الوقف: {fp(s['stop'])} ({pct(s['stop']):.1f}%)",
        news_line(news),
        "",
        "👀 نهاية التجميع (Spring) — إذا كسر القمة يجيك 🚀",
    ]
    send(f"🪤 Spring — {sym} نهاية التجميع | {fp(p)}", "\n".join(lines), click=chart(sym), priority=5, tags=["mouse_trap"])
def alert_absorb(sym, s, news):
    lines = [
        f"🧲 السعر ثابت بين {fp(s['lo'])} و {fp(s['hi'])} — وسيولة تدخل بدون ما يتحرك",
        f"💵 {s['n']} دفعات شراء كبيرة آخر 90 دقيقة (~{s['dollars'] / 1000:.0f} ألف دولار، أكبرها {s['mx']:.0f}× المعتاد)",
        f"🕒 آخر دفعة قبل {s['ago']} دقيقة",
        f"💰 السعر: {fp(s['price'])}",
        news_line(news),
        "",
        "👀 مضارب يجمّع — السهم جاهز ينفجر. إذا انطلق يجيك 🚀",
    ]
    send(f"🧲 تجميع مضارب — {sym}", "\n".join(lines), click=chart(sym), priority=4, tags=["magnet"])
def alert_boom(sym, s, news):
    lines = [
        f"📈 {s['mv15']:+.0f}% خلال 15 دقيقة (من {fp(s['lo15'])})" + (f" | {s['chg']:+.0f}% عن إغلاق أمس" if s['chg'] else ""),
        f"💰 السعر: {fp(s['price'])} | أعلى اليوم: {fp(s['hi'])}",
        (f"💵 تداول آخر 15 دقيقة: ~{s['dollars'] / 1000:.0f} ألف دولار" if s['dollars'] else "💵 ⚠️ بدون حجم (بريماركت)"),
        news_line(news),
        "",
        "⚠️ مو دخول — السهم طار. انتظر تجميع جديد (يجيك 🟡 أو 🚀)",
    ]
    send(f"⚡ انفجر — {sym}", "\n".join(lines), click=chart(sym), priority=3, tags=["zap"])
def alert_money(sym, s, news):
    lines = [
        f"💵 حجم الشمعة {s['volx']:.1f}× المعتاد (~{s['dollars'] / 1000:.0f} ألف دولار متوقع للشمعة) — شمعة خضراء",
        base_span(s),
        f"📦 التجميع: {fp(s['lo'])} — {fp(s['hi'])}",
        f"💰 السعر: {fp(s['price'])} (ما كسر قمة التجميع للحين)",
        news_line(news),
        "",
        "👀 مضارب يجمّع؟ إذا كسر القمة يجيك 🚀",
    ]
    send(f"💵 سيولة مفاجئة — {sym}", "\n".join(lines), click=chart(sym), priority=4, tags=["moneybag"])
def alert_move(sym, s, news):
    p = s["price"]
    pct = lambda x: (x / p - 1) * 100
    lines = [
        s["rate"][1] if s.get("rate") else "",
        f"💰 الدخول: {fp(p)} (الشمعة فتحت {fp(s['open'])} — لها {s['sec']} ثانية)",
        (f"📦 صندوق تجميع عرضي {s['box_n'] * BAR_MIN / 60:.1f} ساعة بين {fp(s['lo'])} و {fp(s['hi'])} — شموع صغيرة وسيولة جافة"
         if s.get("box") else f"⚡ زخم مفاجئ — بداية دخول مضارب"),
        ((f"💥 أول شمعة خضراء تخترق الصندوق بسيولة ضخمة {s['volx']:.0f}× حجم التجميع" if not s.get("ext") else
          f"💥 أول شمعة خضراء تخترق الصندوق بقوة ({(s['price'] / s['hi'] - 1) * 100:+.1f}%)") if s.get("box") else
         f"🧱 كسر أعلى سعر في آخر 90 دقيقة ({fp(s['hi'])}) — الشمعة {(s['price'] / s['open'] - 1) * 100:+.1f}%" if not s.get("from_spring") else
         f"🟩 شمعة خضراء كبيرة تجاوزت مستوى الـ Spring ({fp(s['sp_hi'])}) بسيولة" if s.get("from_spring")
         else f"🧱 كسر قمة التجميع {fp(s['hi'])} (التجميع {fp(s['lo'])} — {fp(s['hi'])})"),
        f"🥇 هدف 1: {fp(s['t1'])} ({pct(s['t1']):+.1f}%)",
        f"🥈 هدف 2: {fp(s['t2'])} ({pct(s['t2']):+.1f}%)",
        f"🥉 هدف 3: {fp(s['t3'])} ({pct(s['t3']):+.1f}%)",
        f"🛑 الوقف: {fp(s['stop'])} ({pct(s['stop']):.1f}%) " + ("تحت شموع الـ Spring" if s.get("from_spring") else "تحت الصندوق" if s.get("box") else "تحت قاع آخر 90 دقيقة"),
        (f"📊 الحجم {s['volx']:.1f}× المعتاد" if not s.get("ext") else
         f"⚡ تداول نشط ({s['act']} من آخر 6 دقايق) — ⚠️ بدون تأكيد حجم (ياهو ما يعطي حجم البريماركت)"),
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    stars = ("⭐" * s["rate"][0] if s["rate"][0] else "☆") if s.get("rate") else ""
    send(f"🚀 زخم {sym} {stars} — بداية دخول مضارب | {fp(p)}", "\n".join(lines), click=chart(sym), priority=5, tags=["rocket"])
import threading
_lock = threading.Lock()
def float_shares(yf, sym):
    fc = _cache.setdefault("float", {})
    if fc.get(sym):
        return fc[sym]
    sh = _cache.get("shares", {}).get(sym)
    if sh:
        fc[sym] = sh
        return sh
    for k in range(2):
        try:
            info = yf.Ticker(sym).info
            v = info.get("floatShares") or info.get("sharesOutstanding") or 0
            if v:
                fc[sym] = v
                return v
        except Exception:
            time.sleep(2 * (k + 1))
    return 0
def rating(yf, sym, d1, s, news):
    """⭐ تقييم قوة الفرصة: فلوت صغير، خبر، حجم ضخم، طالع اليوم، سيولة اليوم"""
    p = s["price"]
    et = d1.index.tz_convert(NY)
    today = et.date == datetime.now(NY).date()
    prev = d1[(~today) & (et.hour * 60 + et.minute < 16 * 60) & (et.hour * 60 + et.minute >= 9 * 60 + 30)]
    pc = float(prev["Close"].iloc[-1]) if len(prev) else 0.0
    chg = (p / pc - 1) * 100 if pc else 0.0
    tday = d1[today]
    dol = float((tday["Close"] * tday["Volume"].fillna(0)).sum())
    fl = float_shares(yf, sym)
    vx = s.get("volx", 0) or 0
    n_age = news[1] if news else None
    marks = [
        bool(fl and fl < 20e6),
        n_age is not None and n_age <= 24 * 60,
        vx >= 10,
        chg >= 10,
        dol >= 1e6,
    ]
    fmt = lambda x: f"{x / 1e6:.1f}M" if x >= 1e6 else f"{x / 1e3:.0f}K"
    parts = [
        ("🔢 فلوت " + fmt(fl)) if fl else "🔢 فلوت ؟",
        ("📰 خبر قبل " + (f"{n_age:.0f} د" if n_age < 120 else f"{n_age / 60:.0f} س")) if n_age is not None else "📰 بدون خبر",
        f"📊 حجم {vx:.0f}×" if vx else "📊 حجم ؟",
        f"📈 اليوم {chg:+.0f}%" if pc else "📈 اليوم ؟",
        f"💵 سيولة اليوم {fmt(dol)}$" if dol else "💵 سيولة ؟",
    ]
    n = sum(marks)
    return n, f"{'⭐' * n}{'☆' * (5 - n)} " + " | ".join(parts)
def alert_tight(sym, s, news):
    w = (s["hi"] / s["lo"] - 1) * 100
    lines = [
        f"📦 مسار عرضي طويل من {s['bdays']} أيام تداول بين {fp(s['d_lo'])} — {fp(s['d_hi'])} ({(s['d_hi'] / s['d_lo'] - 1) * 100:.0f}%)",
        f"🔍 آخر ساعة ضيّق أكثر: {fp(s['lo'])} — {fp(s['hi'])} ({w:.1f}%) قريب من الدعم",
        f"💰 السعر الحين: {fp(s['price'])} — يضغط على سقف النطاق",
        f"🎯 الدخول لما يكسر {fp(s['hi'])} بقوة — يجيك 🚀",
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    send(f"🟡 قبل الانفجار {sym} — تجميع ضيق | {fp(s['price'])}", "\n".join(lines), click=chart(sym), priority=4, tags=["eyes"])
def manage(yf, state, sym, d1, now):
    """متابعة الصفقة: 💥 انفجار ← 🔁 استمرار ← 🔴 خروج"""
    ps = state["pos"][sym]
    _, d = to_bars(d1)
    if len(d) < 12:
        return 0
    since = d[d.index >= pd.Timestamp(ps["bar"], unit="s", tz="UTC")]
    if not len(since):
        return 0
    p = float(d["Close"].iloc[-1])
    peak = max(ps["peak"], float(since["High"].max()))
    ps["peak"] = peak
    e = ps["e"]
    gain = lambda x: (x / e - 1) * 100
    live = (now - d.index[-1].to_pydatetime()).total_seconds() < BAR_MIN * 60
    closed = d.iloc[:-1] if live else d
    ema9 = closed["Close"].ewm(span=9, adjust=False).mean()
    after = closed[closed.index > pd.Timestamp(ps["bar"], unit="s", tz="UTC")]
    msg, title, tag, done = None, None, None, False
    if time.time() - ps["t"] > POS_MAX_HOURS * 3600 or not session(now):
        with _lock:
            state["pos"].pop(sym, None)
        return 0
    stop = max(ps["stop"], e) if ps["boom"] else ps["stop"]       # بعد الانفجار الوقف على الدخول
    trail = peak * (1 - TRAIL_PCT / 100)
    faded = (len(after) >= 3 and all(float(after["Close"].iloc[-k]) < float(ema9.iloc[-k])
                                       and float(after["Close"].iloc[-k]) < float(after["Open"].iloc[-k]) for k in (1, 2)))
    if p <= stop:
        title, tag, done = f"🔴 خروج {sym} — ضرب الوقف | {fp(p)}", "red_circle", True
        why = "🛑 السعر نزل تحت الوقف"
    elif ps["boom"] and p <= trail:
        title, tag, done = f"🔴 خروج {sym} — جني ربح | {fp(p)}", "red_circle", True
        why = f"📉 نزل {TRAIL_PCT:.0f}% من القمة {fp(peak)} — المضارب بدأ يبيع"
    elif faded:
        title, tag, done = f"🔴 خروج {sym} — الزخم انتهى | {fp(p)}", "red_circle", True
        why = "📉 شمعتين حمر تحت متوسط 9 — المضارب طلع"
    elif not ps["boom"] and peak >= e * (1 + EXPLODE_PCT / 100):
        ps["boom"], ps["note"] = True, peak
        title, tag = f"💥 انفجار {sym} {gain(peak):+.1f}% | {fp(p)}", "boom"
        why = f"🚀 طار من الدخول {fp(e)} إلى {fp(peak)}\n🛡️ ارفع الوقف على الدخول {fp(e)} — الخروج لو نزل تحت {fp(trail)}"
    elif (ps["boom"] and peak >= ps["note"] * (1 + CONT_STEP / 100) and len(after)
          and float(after["Close"].iloc[-1]) > float(ema9.iloc[-1])):
        ps["note"] = peak
        title, tag = f"🔁 استمرار {sym} {gain(peak):+.1f}% | {fp(p)}", "repeat"
        why = f"💪 المضارب لسع موجود — قمة جديدة {fp(peak)} والسعر فوق متوسط 9\n🛡️ الوقف المتحرك: {fp(trail)}"
    if not title:
        return 0
    if done:
        with _lock:
            state["pos"].pop(sym, None)
            state["moves"][sym] = time.time()
    lines = [why, f"💰 الدخول {fp(e)} ← الحين {fp(p)} ({gain(p):+.1f}%) | القمة {fp(peak)} ({gain(peak):+.1f}%)", "",
             news_line(latest_news(yf, sym)),
             f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    send(title, "\n".join(lines), click=chart(sym), priority=5 if not done else 4, tags=[tag])
    return 1
def get_frame(data, sym, n):
    if isinstance(data.columns, pd.MultiIndex):
        if sym not in data.columns.get_level_values(0):
            return None
        return data[sym]
    return data if n == 1 else None
def long_base_days(yf, sym, mid):
    """كم يوم السهم قاعد يجمّع عند هذا المستوى (من الشارت اليومي، لين 6 شهور)"""
    key = f"daily_{sym}_{datetime.now(NY).date()}"
    if key not in _cache:
        try:
            d = yf.Ticker(sym).history(period="1y", interval="1d", auto_adjust=False)
            d.index = d.index.tz_convert(NY) if d.index.tz is not None else d.index
            _cache[key] = d[[x.date() < datetime.now(NY).date() for x in d.index]]
        except Exception as e:
            log(f"daily {sym} failed: {e}")
            _cache[key] = None
    d = _cache[key]
    if d is None or d.empty or mid <= 0:
        return 0
    n = 0
    for _, r in d.iloc[::-1].iterrows():
        if (abs(float(r["Close"]) / mid - 1) * 100 <= LONG_BASE_BAND and float(r["High"]) <= mid * (1 + 2 * LONG_BASE_BAND / 100)
                and float(r["Low"]) >= mid * (1 - 2 * LONG_BASE_BAND / 100)):
            n += 1
        else:
            break
    return n
def daily_base(yf, sym):
    """التجميع العرضي بالأيام: (عدد الأيام، قمة النطاق، قاع النطاق) — من أمس ورا"""
    long_base_days(yf, sym, 1.0)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    if d is None or d.empty:
        return 0, 0.0, 0.0
    hi, lo, n = 0.0, float("inf"), 0
    for _, r in d.iloc[::-1].iterrows():
        h, l = max(hi, float(r["High"])), min(lo, float(r["Low"]))
        if l <= 0 or (h / l - 1) * 100 > LONG_BASE_BAND:
            break
        hi, lo, n = h, l, n + 1
    return n, hi, (lo if n else 0.0)
def low_5d(yf, sym, d1):
    """أقل سعر في آخر 5 أيام (من الشارت اليومي + اليوم)"""
    long_base_days(yf, sym, 1.0)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    lows = []
    if d is not None and not d.empty:
        lows.append(float(d["Low"].iloc[-5:].min()))
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == datetime.now(NY).date()]
    if len(tday):
        lows.append(float(tday["Low"].min()))
    lows = [x for x in lows if x > 0]
    return min(lows) if lows else 0.0
def daily_drop(yf, sym, mid):
    """كم % السعر تحت أعلى إغلاق في آخر 10 أيام (موجب = نزول)"""
    long_base_days(yf, sym, mid)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    if d is None or d.empty or mid <= 0:
        return 0.0
    mx = float(d["Close"].iloc[-DOWNTREND_DAYS:].max())
    return (1 - mid / mx) * 100 if mx > 0 else 0.0
def base_span(s):
    days = s.get("days", 0)
    w = (s["hi"] / s["lo"] - 1) * 100 if s.get("lo") else 0
    span = f"{days // 21} شهر تقريباً ({days} يوم تداول)" if days >= 22 else f"{days} أيام"
    return f"📦 تجميع عرضي {span} بين {fp(s['lo'])} و {fp(s['hi'])} ({w:.0f}%)"
def pine15(d1):
    """ترجمة حرفية لكود Pine «صائد الانفجار < $5 (قبل بشمعة/شمعتين + الانفجار الفعلي - 15m)»"""
    d = d1.resample(f"{P_TF}min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    if len(d) < 36:
        return None
    o, h, l, c, v = d["Open"], d["High"], d["Low"], d["Close"], d["Volume"].fillna(0)
    price_ok = c <= P_MAX_PRICE
    vol_sma = v.rolling(20).mean()
    liq_ok = vol_sma >= P_MIN_VOL_AVG
    rvol = (v / vol_sma.where(vol_sma > 0)).fillna(0.0)
    box_hi = h.shift(1).rolling(P_RANGE_LEN).max()
    box_lo = l.shift(1).rolling(P_RANGE_LEN).min()
    box_mid = (box_hi + box_lo) * 0.5
    width = ((box_hi - box_lo) / box_lo * 100).where(box_lo > 0, 999.0)
    basis = c.rolling(20).mean()
    dev = 2.0 * c.rolling(20).std(ddof=0)
    bbw = ((2 * dev) / basis * 100).where(basis > 0, 999.0)
    compressed = (width <= P_MAX_RANGE) | (bbw < bbw.shift(1).rolling(12).min() * 1.15)
    r = rsi(c, 14)
    mom_up = (r >= 48.0) & (r <= 70.0) & (c >= box_mid)
    bull = c > o
    body_top = pd.concat([o, c], axis=1).max(axis=1)
    rng = h - l
    body_ratio = ((c - o).abs() / rng.where(rng > 0) * 100).fillna(0.0)
    upper_ratio = ((h - body_top) / rng.where(rng > 0) * 100).fillna(0.0)
    # المرحلة الأولى: قبل الانفجار بشمعة أو شمعتين
    under_ceiling = (c < box_hi) & (c >= box_hi * (1 - P_NEAR_TOP / 100))
    pre_win = price_ok & liq_ok & compressed & under_ceiling & bull & mom_up & (rvol >= P_RVOL_PRE_MIN) & (rvol < P_RVOL_PRE_MAX)
    # المرحلة الثانية: الشمعة اللي تنفجر فعلياً
    real_break = (c > box_hi) & (h > box_hi)
    clean = bull & (body_ratio >= P_MIN_BODY) & (upper_ratio <= P_MAX_WICK)
    real_vol = (rvol >= P_RVOL_REAL) & (v > v.shift(1).rolling(5).max() * 0.9)
    burst = price_ok & liq_ok & real_break & clean & real_vol
    pre_sig = bool(pre_win.iloc[-1]) and not bool(pre_win.iloc[-2]) and not bool(pre_win.iloc[-3])
    brk_sig = bool(burst.iloc[-1]) and not bool(burst.iloc[-2])
    a = atr(d, P_ATR_LEN)
    i = -1
    vals = {"price": float(c.iloc[i]), "open": float(o.iloc[i]), "box_hi": float(box_hi.iloc[i]), "box_lo": float(box_lo.iloc[i]),
            "width": float(width.iloc[i]), "rvol": float(rvol.iloc[i]), "rsi": float(r.iloc[i]),
            "stop": float(min(box_hi.iloc[i] * 0.99, l.iloc[i]) - a.iloc[i] * P_SL_MULT),
            "bar": int(d.index[i].timestamp())}
    return pre_sig, brk_sig, vals
def hunter_bars(d1):
    """شموع 15 دقيقة للجلسة الرسمية بس (زي yf.download بدون prepost)"""
    et = d1.index.tz_convert(NY)
    m = et.hour * 60 + et.minute
    rth = d1[(m >= 9 * 60 + 30) & (m < 16 * 60)]
    return rth.resample("15min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
def h_sleepy(df, end):
    """التجميع عند الشمعة رقم end (بدون الشمعة نفسها)"""
    old = df.iloc[end - 20:end]
    last8 = old.iloc[-8:]
    pc = df["Close"].shift(1)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - pc).abs(), (df["Low"] - pc).abs()], axis=1).max(axis=1)
    a = float(tr.rolling(14).mean().iloc[end])
    avg_rng = float((last8["High"] - last8["Low"]).mean())
    hi, lo = float(last8["High"].max()), float(last8["Low"].min())
    return a, old, last8, (avg_rng <= a * 0.75 and (hi - lo) <= a * 3.5), hi, lo
def h_alert(state, sym, event, candle, title, lines, yf, prio=4, tag="blue_circle"):
    with _lock:
        al = state["hunter"].setdefault("alerts", {})
        key = f"{sym}_{event}"
        if al.get(key) == candle:
            return 0
        al[key] = candle
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    body = lines + ["", news_line(news), f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    send(title, "\n".join(body), click=chart(sym), priority=prio, tags=[tag])
    return 1
def check_hunter(yf, state, sym, d1, now):
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    df = hunter_bars(d1)
    if len(df) < 30:
        return 0
    cur, prev = df.iloc[-1], df.iloc[-2]
    price, open_p, low = float(cur["Close"]), float(cur["Open"]), float(cur["Low"])
    high, volume = float(cur["High"]), float(cur["Volume"])
    if not (MIN_PRICE <= price < MAX_PRICE):
        return 0
    candle = str(df.index[-1])
    a, old, last8, sleepy, range_high, range_low = h_sleepy(df, len(df) - 1)
    if not np.isfinite(a) or a <= 0:
        return 0
    avg_volume = float(old["Volume"].mean())
    if avg_volume <= 0:
        return 0
    rvol = volume / avg_volume
    green = price > open_p
    support, resistance = range_low, range_high
    previous_low = float(old.iloc[-8:]["Low"].min())
    previous_high = float(old.iloc[-5:]["High"].max())
    hs = state["hunter"]
    n = 0
    P = lambda x: f"${x:.4f}"
    # STAGE 1: التجميع (مرة وحدة لما يبدأ التجميع، مو كل شمعة)
    if sleepy:
        was = h_sleepy(df, len(df) - 2)[3] if len(df) > 31 else False
        hour = [t for t in hs.setdefault("cons_hour", []) if time.time() - t < 3600]
        if not was and len(hour) < H_CONS_MAX_PER_HOUR:
            if h_alert(state, sym, "CONSOLIDATION", candle, f"🔵 مرحلة التجميع — مراقبة {sym} | {P(price)}",
                       [f"📍 قاع النطاق: {P(support)}", f"📍 قمة النطاق: {P(resistance)}",
                        "⏳ شموع متقاربة وحركة عرضية.", "نراقب بداية الحركة."], yf):
                hs["cons_hour"] = hour + [time.time()]
                n += 1
    # STAGE 2: حركة مبكرة
    if sleepy and high > previous_high and green and price > float(prev["Close"]) and rvol >= 0.8:
        n += h_alert(state, sym, "EARLY", candle, f"🔵 انتبه سهم تحرك — إشارة مبكرة {sym} | {P(price)}",
                     [f"📊 RVOL: {rvol:.2f}", "السهم بدأ يتجاوز الشموع المتقاربة.", "راقب الاختراق والتأكيد."], yf)
    # STAGE 3: تنظيف / سحب سيولة
    if low < previous_low and price > previous_low and green and rvol >= 0.8:
        hs.setdefault("cleaned", {})[sym] = candle
        n += h_alert(state, sym, "CLEANING", candle, f"🟠 تنظيف محتمل — سحب سيولة {sym} | {P(price)}",
                     [f"📍 القاع السابق: {P(previous_low)}", "📍 استعادة السعر فوق القاع.",
                      "⚠️ ننتظر اختراق المقاومة لتأكيد الدخول."], yf, tag="orange_circle")
    # STAGE 4 + 5: اختراق / شمعة ثانية
    breakout = price > resistance and green and (price - open_p) >= a * 0.30 and rvol >= H_MIN_RVOL
    second = breakout and float(prev["Close"]) > float(prev["Open"]) and price > float(prev["High"]) and rvol >= H_MIN_RVOL
    was_cleaned = sym in hs.get("cleaned", {})
    if breakout:
        entry = price
        stop = max(support - a * 0.15, entry - a * 1.2)
        if stop >= entry:
            stop = entry - a
        risk = entry - stop
        t1, t2, t3 = entry + risk * 1.5, entry + risk * 2.5, entry + risk * 3.5
        signal = ("شمعة ثانية قوية - تأكيد دخول" if second else
                  "اختراق بعد التنظيف - دخول محتمل" if was_cleaned else "انفجار مباشر بدون تنظيف - دخول محتمل")
        n += h_alert(state, sym, "ENTRY", candle, f"🟢 تأكيد حركة — {signal} 🚀 {sym} | {P(price)}",
                     [f"📊 RVOL: {rvol:.2f}", f"📍 المقاومة المخترقة: {P(resistance)}", f"📍 الدعم: {P(support)}",
                      f"🎯 نقطة الدخول المرجعية: {P(entry)}", f"🛑 وقف الخسارة: {P(stop)}",
                      f"🎯 الهدف الأول: {P(t1)}", f"🎯 الهدف الثاني: {P(t2)}", f"🎯 الهدف الثالث: {P(t3)}",
                      "⚠️ دخول محتمل وليس ضماناً للنجاح."], yf, prio=5, tag="rocket")
        pos = hs.setdefault("positions", {})
        if sym not in pos:
            pos[sym] = {"entry": entry, "stop": stop, "target1": t1, "target2": t2, "target3": t3,
                        "created": candle, "reached": []}
    # STAGE 6: الأهداف والوقف
    position = hs.get("positions", {}).get(sym)
    if position and candle != position["created"]:
        if price <= position["stop"]:
            n += h_alert(state, sym, "STOP", candle, f"🔴 تنبيه وقف الخسارة {sym} | {P(price)}",
                         [f"الوقف: {P(position['stop'])}"], yf, prio=5, tag="red_circle")
            hs["positions"].pop(sym, None)
            return n
        for key, tp, name in (("TARGET1", position["target1"], "الأول"), ("TARGET2", position["target2"], "الثاني"),
                              ("TARGET3", position["target3"], "الثالث")):
            if price >= tp and key not in position["reached"]:
                n += h_alert(state, sym, key, candle, f"🎯 تحقق الهدف {name} {sym} | {P(price)}",
                             [f"مستوى الهدف: {P(tp)}"], yf, prio=5, tag="dart")
                position["reached"].append(key)
        if "TARGET3" in position["reached"]:
            hs["positions"].pop(sym, None)
    return n
def e_send(title, lines, sym, prio=5, tag="rocket"):
    lines = lines + [f"🕒 {datetime.now(RIYADH).strftime('%H:%M:%S')} بتوقيت الرياض — {session_name()}"]
    send(title, "\n".join(lines), click=chart(sym), priority=prio, tags=[tag])
def check_early(yf, state, sym, d1, now):
    """ترجمة كود MOMENTUM HUNTER PRO - EARLY EXPLOSION"""
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    m = et.hour * 60 + et.minute
    df = d1[(m >= 9 * 60 + 30) & (m < 16 * 60)].copy()          # prepost=False
    df.index = df.index.tz_convert(NY)
    if len(df) < 100:
        return 0
    es = state["hunter"].setdefault("early", {"alerts": {}, "positions": {}})
    n = 0
    last, prev1 = df.iloc[-1], df.iloc[-2]
    price, minute_open, minute_volume = float(last["Close"]), float(last["Open"]), float(last["Volume"])
    # ===== مراقبة الصفقة (الوقف والأهداف) =====
    p = es["positions"].get(sym)
    if p:
        if price <= p["stop"]:
            e_send(f"🔴 وقف الخسارة: {sym} | ${price:.4f}", [f"السعر: ${price:.4f}", f"الوقف: ${p['stop']:.4f}"], sym, tag="red_circle")
            es["positions"].pop(sym, None)
            n += 1
        else:
            for key, value, name in (("TARGET1", p["target1"], "الأول"), ("TARGET2", p["target2"], "الثاني"),
                                     ("TARGET3", p["target3"], "الثالث")):
                if price >= value and key not in p["reached"]:
                    e_send(f"🎯 تحقق الهدف {name} {sym} | ${price:.4f}", [f"السهم: {sym}", f"السعر: ${price:.4f}"], sym, tag="dart")
                    p["reached"].append(key)
                    n += 1
            if "TARGET3" in p["reached"]:
                es["positions"].pop(sym, None)
    if not (MIN_PRICE <= price < MAX_PRICE):
        return n
    bars = df.resample("15min", origin="start_day", offset="9h30min").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    if len(bars) < 30:
        return n
    completed, current15 = bars.iloc[:-1], bars.iloc[-1]
    if len(completed) < 25:
        return n
    candle_time = str(bars.index[-1])
    pc = completed["Close"].shift(1)
    tr = pd.concat([completed["High"] - completed["Low"], (completed["High"] - pc).abs(), (completed["Low"] - pc).abs()], axis=1).max(axis=1)
    a = float(tr.rolling(14).mean().iloc[-1])
    if not np.isfinite(a) or a <= 0:
        return n
    closes = completed["Close"]
    middle = closes.rolling(E_BB_PERIOD).mean()
    std = closes.rolling(E_BB_PERIOD).std()
    upper, lower = middle + E_BB_STD * std, middle - E_BB_STD * std
    bb_upper = float(upper.iloc[-1])
    bandwidth = (upper - lower) / middle.replace(0, np.nan)
    current_width, previous_width = float(bandwidth.iloc[-1]), float(bandwidth.iloc[-2])
    squeeze = current_width <= float(bandwidth.iloc[-60:].median()) * 0.85
    band_expanding = current_width >= previous_width
    old = completed.iloc[-8:]
    support, resistance = float(old["Low"].min()), float(old["High"].max())
    sleepy = float((old["High"] - old["Low"]).mean()) <= a * 0.75 and (resistance - support) <= a * 3.5
    base_ready = sleepy or squeeze
    avg_1m = float(df["Volume"].iloc[-21:-1].mean())
    if avg_1m <= 0:
        return n
    rvol = minute_volume / avg_1m
    green_minute = price > minute_open
    bullish_15m = price > float(current15["Open"])
    prev_price = float(prev1["Close"])
    momentum = price > prev_price and (price - prev_price) / prev_price >= 0.002
    current_low = float(current15["Low"])
    cleaning = current_low < support and price > support and bullish_15m
    breakout = (price > resistance and price > bb_upper and base_ready and rvol >= E_MIN_RVOL
                and (green_minute or bullish_15m) and momentum)
    not_late = price <= resistance + a * 0.60
    if not breakout or not not_late:
        return n
    entry = price
    stop = (min(support, current_low) if cleaning else support) - a * 0.10
    if stop >= entry:
        return n
    risk = entry - stop
    t1, t2, t3 = entry + risk * 1.5, entry + risk * 2.5, entry + risk * 3.5
    key = f"{sym}_{candle_time}"
    with _lock:
        if es["alerts"].get(key):
            return n
        es["alerts"][key] = True
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    signal = "اختراق بعد تنظيف محتمل" if cleaning else "بداية انفجار - اختراق مبكر"
    e_send(f"🚀🚀 تأكيد اختراق مبكر {sym} | ${price:.4f}", [
        f"📊 RVOL: {rvol:.2f}",
        f"📈 Bollinger: اختراق الحد العلوي: نعم | انضغاط سابق: {'نعم' if squeeze else 'لا'} | اتساع: {'نعم' if band_expanding else 'لم يتأكد بعد'}",
        f"⚡ نوع الحركة: {signal}",
        f"🧹 تنظيف: {'نعم' if cleaning else 'لا'}",
        f"📍 المقاومة المخترقة: ${resistance:.4f}",
        f"📍 الدعم: ${support:.4f}",
        f"🎯 الدخول المرجعي: ${entry:.4f}",
        f"🛑 وقف الخسارة: ${stop:.4f}",
        f"🎯 الهدف الأول: ${t1:.4f}",
        f"🎯 الهدف الثاني: ${t2:.4f}",
        f"🎯 الهدف الثالث: ${t3:.4f}",
        "",
        news_line(news),
        "⚠️ إشارة فنية احتمالية وليست ضماناً.",
    ], sym)
    es["positions"][sym] = {"entry": entry, "stop": stop, "target1": t1, "target2": t2, "target3": t3,
                            "created": candle_time, "reached": []}
    return n + 1
def pine_bottom(d1):
    """ترجمة حرفية لكود Pine «صائد الانفجار من تحت < $5 (مخفف - 15m)»"""
    d = d1.resample(f"{B_TF}min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    if len(d) < 22:
        return None
    o, h, l, c, v = d["Open"], d["High"], d["Low"], d["Close"], d["Volume"].fillna(0)
    price_ok = c <= B_MAX_PRICE
    vol_sma = v.rolling(20).mean()
    liq_ok = vol_sma >= B_MIN_VOL_AVG
    rvol = (v / vol_sma.where(vol_sma > 0)).fillna(0.0)
    box_hi = h.shift(1).rolling(B_RANGE_LEN).max()
    box_lo = l.shift(1).rolling(B_RANGE_LEN).min()
    width = ((box_hi - box_lo) / box_lo * 100).where(box_lo > 0, 999.0)
    near_bot = (l <= box_lo * (1 + B_NEAR_BOT / 100)) & (c > box_lo * 0.985)
    bull = c > o
    r = rsi(c, 14)
    a = atr(d, B_ATR_LEN)
    body = (c - o).abs()
    rng = h - l
    body_ratio = (body / rng.where(rng > 0) * 100).fillna(0.0)
    in_base = price_ok & liq_ok & (width <= B_MAX_RANGE)
    before = in_base & near_bot & bull & (r <= B_MAX_RSI) & (rvol >= B_RVOL_BEFORE) & (rvol < B_RVOL_BURST)
    burst = in_base & near_bot & bull & (rvol >= B_RVOL_BURST) & (body_ratio >= 40.0)
    pre_sig = bool(before.iloc[-1]) and not bool(before.iloc[-2]) and not bool(burst.iloc[-1])
    brk_sig = bool(burst.iloc[-1]) and not bool(burst.iloc[-2])
    i = -1
    vals = {"price": float(c.iloc[i]), "open": float(o.iloc[i]), "box_hi": float(box_hi.iloc[i]), "box_lo": float(box_lo.iloc[i]),
            "width": float(width.iloc[i]), "rvol": float(rvol.iloc[i]), "rsi": float(r.iloc[i]),
            "stop": float(min(box_lo.iloc[i], l.iloc[i]) - a.iloc[i] * B_SL_MULT),
            "bar": int(d.index[i].timestamp())}
    return pre_sig, brk_sig, vals
def alert_bottom_pre(sym, s, news):
    lines = [
        f"💰 السعر: {fp(s['price'])} | RVOL: {s['rvol']:.2f} | RSI: {s['rsi']:.0f}",
        f"📍 قاع المسار: {fp(s['box_lo'])} (المسار {fp(s['box_lo'])} — {fp(s['box_hi'])} | {s['width']:.1f}%)",
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    send(f"⚠️ قبل الانفجار (من تحت) {sym} (15m) | {fp(s['price'])}", "\n".join(lines), click=chart(sym), priority=4, tags=["warning"])
def alert_bottom_brk(sym, s, news):
    p = s["price"]
    lines = [
        f"💰 السعر: {fp(p)} | RVOL: {s['rvol']:.2f}",
        f"📍 من قاع المسار {fp(s['box_lo'])} (المسار {fp(s['box_lo'])} — {fp(s['box_hi'])})",
        f"🛑 وقف مقترح (أسفل القاع): {fp(s['stop'])} ({(s['stop'] / p - 1) * 100:.1f}%)",
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    send(f"🚀 انفجار من تحت {sym} (15m) | {fp(p)}", "\n".join(lines), click=chart(sym), priority=5, tags=["rocket"])
def check_bottom(yf, state, sym, d1, now):
    """🟢 الدخول من تحت (قريب من الدعم) — كود «صائد الانفجار من تحت»"""
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 60 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    r = pine_bottom(d1)
    if not r:
        return 0
    pre_sig, brk_sig, s = r
    n = 0
    for kind, on in (("bbrk", brk_sig),):                    # بدون ⚠️ قبل الانفجار
        if not on:
            continue
        with _lock:
            seen = state["pine"].setdefault(sym, {})
            if seen.get(kind) == s["bar"]:
                continue
            seen[kind] = s["bar"]
            state["watch"][sym] = time.time()
        find_exchange(yf, sym)
        news = latest_news(yf, sym)
        (alert_bottom_pre if kind == "bpre" else alert_bottom_brk)(sym, s, news)
        n += 1
    return n
def pt_send(title, lines, sym, news, prio, tag):
    body = lines + ["", news_line(news), f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    send(title, "\n".join(body), click=chart(sym), priority=prio, tags=[tag])
def check_pattern(yf, state, sym, d1, now):
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 60 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    _, d = to_bars(d1)
    if len(d) < PT_MIN_BARS + 3:
        return 0
    elapsed = (now - d.index[-1].to_pydatetime()).total_seconds()
    live = elapsed < BAR_MIN * 60
    closed = d.iloc[:-1] if live else d
    ps = state["pine"].setdefault(sym, {})
    n = 0
    # ===== ① الشمعة المتجاوزة (آخر شمعة مسكّرة) بعد شموع متراصة =====
    b = closed.iloc[-1]
    bo, bh, bl, bc, bv = (float(b[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
    hi, lo, k = 0.0, float("inf"), 0
    for i in range(len(closed) - 2, max(-1, len(closed) - 2 - PT_MAX_BARS), -1):
        h2, l2 = max(hi, float(closed["High"].iloc[i])), min(lo, float(closed["Low"].iloc[i]))
        if l2 <= 0 or (h2 / l2 - 1) * 100 > PT_BOX_MAX:
            break
        hi, lo, k = h2, l2, k + 1
    bar_t = int(closed.index[-1].timestamp())
    if k >= PT_MIN_BARS and ps.get("pt_alert") != bar_t and time.time() - ps.get("pt_t", 0) > PT_COOLDOWN_MIN * 60:
        box = closed.iloc[len(closed) - 1 - k:len(closed) - 1]
        small = float((box["High"] - box["Low"]).mean()) <= (hi - lo) * PT_SMALL + 1e-9
        rg = max(bh - bl, 1e-9)
        bvol = float(box["Volume"].mean())
        if bvol > 0:
            vol_ok = bv >= bvol * PT_VOL_X and bv * bc >= PT_MIN_DOLLARS
        else:                                  # بريماركت بدون حجم: لازم صفقات في كل دقايق الشمعة وجسم 1% فأكثر
            mins = int(((d1.index >= closed.index[-1]) & (d1.index < closed.index[-1] + pd.Timedelta(minutes=BAR_MIN))).sum())
            vol_ok = mins >= BAR_MIN and (bc / bo - 1) * 100 >= PT_PRE_UP
        if (small and bc > bo and bc >= hi * (1 + PT_BREAK / 100) and (bc - bo) / rg >= PT_BODY and vol_ok
                and PT_MIN_PRICE <= bc < MAX_PRICE):
            with _lock:
                ps["pt_alert"] = bar_t
                ps["pt_t"] = time.time()
                ps["pt"] = {"bar": bar_t, "hi": bh, "lo": bl, "box_hi": hi, "box_lo": lo, "k": k}
                state["watch"][sym] = time.time()
            find_exchange(yf, sym)
            news = latest_news(yf, sym)
            pt_send(f"🔔 تنبيه {sym} — شمعة تجاوزت التجميع | {fp(bc)}", [
                f"📦 شموع متراصة {k * BAR_MIN} دقيقة بين {fp(lo)} — {fp(hi)} ({(hi / lo - 1) * 100:.1f}%)",
                f"🕯️ الشمعة المتجاوزة سكّرت {fp(bc)} فوق قمة النطاق {fp(hi)}" + (f" — حجمها {bv / bvol:.1f}×" if bvol > 0 else ""),
                f"🎯 الدخول لما الشمعة الجاية تكسر {fp(bh)} — يجيك 🟢",
            ], sym, news, 4, "bell")
            n += 1
    # ===== ② بداية الشمعة المنفجرة = الدخول =====
    pt = ps.get("pt")
    if pt and live:
        after = int((d.index > pd.Timestamp(pt["bar"], unit="s", tz="UTC")).sum())   # كم شمعة بعد المتجاوزة (مع الحالية)
        lv = d.iloc[-1]
        c, o = float(lv["Close"]), float(lv["Open"])
        if after > PT_ENTRY_BARS:
            ps.pop("pt", None)
        elif c > pt["hi"] * 1.002 and c > o and ps.get("pt_entry") != pt["bar"]:
            with _lock:
                ps["pt_entry"] = pt["bar"]
                ps.pop("pt", None)
            stop = min(pt["lo"], pt["box_hi"]) * 0.995
            risk = max(c - stop, c * 0.005)
            find_exchange(yf, sym)
            news = latest_news(yf, sym)
            pt_send(f"🟢 دخول {sym} — بداية الشمعة المنفجرة | {fp(c)}", [
                f"💰 الدخول: {fp(c)} — كسر قمة الشمعة المتجاوزة {fp(pt['hi'])}",
                f"📦 التجميع: {fp(pt['box_lo'])} — {fp(pt['box_hi'])}",
                f"🛑 الوقف: {fp(stop)} ({(stop / c - 1) * 100:.1f}%) تحت الشمعة المتجاوزة",
                f"🥇 هدف 1: {fp(c + risk)} ({risk / c * 100:+.1f}%)",
                f"🥈 هدف 2: {fp(c + 2 * risk)} ({2 * risk / c * 100:+.1f}%)",
            ], sym, news, 5, "green_circle")
            n += 1
    return n
def ush_analyze(df):
    """نفس دالة analyze في الكود"""
    if len(df) < 25:
        return None
    o, h, l, c, v = (df[k].astype(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    price = float(c.iloc[-1])
    if not MIN_PRICE < price < MAX_PRICE:
        return None
    co, cl, cc, cv = float(o.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1]), float(v.iloc[-1])
    prev_high = float(h.iloc[-(USH_CONS_BARS + 1):-1].max())
    prev_low = float(l.iloc[-(USH_CONS_BARS + 1):-1].min())
    avg_volume = float(v.iloc[-21:-1].mean())
    if avg_volume <= 0:
        return None
    rvol = cv / avg_volume
    range_pct = (prev_high - prev_low) / max(prev_low, 0.0001) * 100
    body_pct = abs(cc - co) / max(co, 0.0001) * 100
    middle, std = c.rolling(20).mean(), c.rolling(20).std()
    upper = middle + 2 * std
    boll = cc > float(upper.iloc[-1]) if pd.notna(upper.iloc[-1]) else False
    breakout = (cc > prev_high * 1.001 and rvol >= USH_RVOL_MIN
                and cc > co and body_pct >= 0.6)        # شرط التجميع صار بالأيام (في check_ush)
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    a = float(tr.rolling(14).mean().iloc[-1])
    if not np.isfinite(a) or a <= 0:
        return None
    stop = min(prev_low, cl - 0.15 * a)
    risk = price - stop
    if risk <= 0 or risk / price > 0.08:
        return None
    return {"price": price, "high": prev_high, "low": prev_low, "rvol": rvol, "range": range_pct, "body": body_pct,
            "stop": stop, "target1": price + risk * 1.5, "target2": price + risk * 2.5, "target3": price + risk * 3.0,
            "breakout": breakout, "bollinger": boll}
def check_ush(yf, state, sym, d1, now):
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    nny = now.astimezone(NY)
    if nny.weekday() >= 5 or not (9 * 60 + 30 <= nny.hour * 60 + nny.minute < 16 * 60):
        return 0                      # خارج الجلسة الرسمية: لا نحلل شموع أمس الميتة
    et = d1.index.tz_convert(NY)
    m = et.hour * 60 + et.minute
    rth = d1[(m >= 9 * 60 + 30) & (m < 16 * 60)]                    # yf.download بدون prepost
    if not len(rth) or rth.index[-1].tz_convert(NY).date() != nny.date():
        return 0
    df = rth.resample("5min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    r = ush_analyze(df)
    if not r:
        return 0
    if r["breakout"]:
        # التجميع بالأيام: السهم عرضي من يوم أو أكثر، والشمعة أول ما تطلع فوق قمته
        days, d_hi, d_lo = daily_base(yf, sym)
        today_bars = df[df.index.tz_convert(NY).date == nny.date()]
        today_prev_hi = float(today_bars["High"].iloc[:-1].max()) if len(today_bars) > 1 else 0.0
        r["breakout"] = (days >= USH_MIN_DAYS and r["price"] > d_hi * 1.001
                         and today_prev_hi <= d_hi * 1.001)
        r["days"], r["d_hi"], r["d_lo"] = days, d_hi, d_lo
    st = state["hunter"].setdefault("ush", {})
    t = time.time()
    old = st.get(sym, {})
    n = 0
    tail = lambda: [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    if r["breakout"]:
        if old.get("stage") != 1 or t - old.get("time", 0) > 1800:
            with _lock:
                st[sym] = {"stage": 1, "time": t, "breakout_price": r["price"], "stop": r["stop"]}
                state["watch"][sym] = t
            find_exchange(yf, sym)
            news = latest_news(yf, sym)
            send(f"🚀 بداية حركة {sym} | ${r['price']:.4f}", "\n".join([
                f"السعر: ${r['price']:.4f}",
                f"📊 بداية اختراق التجميع — عرضي من {r['days']} {'يوم' if r['days'] == 1 else 'أيام'} بين ${r['d_lo']:.4f} و ${r['d_hi']:.4f} ({(r['d_hi'] / r['d_lo'] - 1) * 100:.1f}%)",
                f"RVOL: {r['rvol']:.2f}x | قوة الشمعة: {r['body']:.2f}%",
                f"Bollinger breakout: {'نعم' if r['bollinger'] else 'لا'}",
                f"🛑 وقف الخسارة: ${r['stop']:.4f}",
                f"🎯 الهدف الأول: ${r['target1']:.4f}",
                f"🎯 الهدف الثاني: ${r['target2']:.4f}",
                f"🎯 الهدف الثالث: ${r['target3']:.4f}",
                "", news_line(news),
                "⚠️ إشارة مبكرة وليست توصية شراء.",
            ] + tail()), click=chart(sym), priority=5, tags=["rocket"])
            n += 1
    elif old.get("stage") == 1:
        bp = old.get("breakout_price", 0)
        if r["price"] > bp and r["price"] > r["low"] and r["rvol"] >= 1.2:
            with _lock:
                st[sym]["stage"] = 2
                st[sym]["confirm_time"] = t
            news = latest_news(yf, sym)
            send(f"🟢 تأكيد حركة {sym} | ${r['price']:.4f}", "\n".join([
                "🟢 انتبه شمعة ثانية احتمال دخول",
                f"السعر الحالي: ${r['price']:.4f}",
                f"تأكيد استمرار الحركة فوق: ${bp:.4f}",
                f"RVOL: {r['rvol']:.2f}x",
                f"🛑 الوقف: ${old['stop']:.4f}",
                f"🎯 الهدف الأول: ${r['target1']:.4f}",
                f"🎯 الهدف الثاني: ${r['target2']:.4f}",
                "", news_line(news),
                "⚠️ انتبه: التأكيد لا يضمن استمرار الصعود.",
            ] + tail()), click=chart(sym), priority=5, tags=["green_circle"])
            n += 1
    if sym in st and (r["price"] < st[sym].get("stop", 0) or t - st[sym].get("time", t) > 3600):
        st.pop(sym, None)
    return n
def check_linked(yf, state, sym, d1, now):
    """الربط: تنبيه 2 = WL دخول مبكر وهو طالع من تجميع أيام | تنبيه 3 = كودك يأكد كسر قمة التجميع"""
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    nny = now.astimezone(NY)
    if nny.weekday() >= 5 or not (9 * 60 + 30 <= nny.hour * 60 + nny.minute < 16 * 60):
        return 0
    et = d1.index.tz_convert(NY)
    m = et.hour * 60 + et.minute
    rth = d1[(m >= 9 * 60 + 30) & (m < 16 * 60)]
    if not len(rth) or rth.index[-1].tz_convert(NY).date() != nny.date():
        return 0
    price = float(rth["Close"].iloc[-1])
    if not (MIN_PRICE < price < MAX_PRICE):
        return 0
    lk = state["hunter"].setdefault("link", {})
    rec = lk.setdefault(sym, {})
    today = str(nny.date())
    if rec.get("day") != today:
        rec.clear(); rec["day"] = today
    t = time.time()
    tail = [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيt الرياض — {session_name()}".replace("بتوقيt", "بتوقيت")]
    today_rth = rth[rth.index.tz_convert(NY).date == nny.date()]
    early_hi = today_rth[today_rth.index < pd.Timestamp(now) - pd.Timedelta(minutes=LINK_WINDOW_MIN)]
    early_hi = float(early_hi["High"].max()) if len(early_hi) else 0.0
    base = None
    def get_base():
        days, d_hi, d_lo = daily_base(yf, sym)
        ok = days >= USH_MIN_DAYS and d_hi > 0 and early_hi <= d_hi * 1.001
        return (days, d_hi, d_lo) if ok else None
    n = 0
    # ===== 🟢 تنبيه 2: WL دخول مبكر =====
    if "t2" not in rec:
        _, d3 = to_bars(d1)
        if len(d3) >= 60:
            L, r_last, vx = pine_signals(d3)
            if L:
                base = get_base()
                if base and base[1] * 0.98 <= price <= base[1] * 1.08:
                    days, d_hi, d_lo = base
                    rk = float(atr(d3, 14).iloc[-1]) * STOP_ATR
                    with _lock:
                        rec["t2"] = t
                        state["watch"][sym] = t
                    find_exchange(yf, sym)
                    news = latest_news(yf, sym)
                    send(f"🟢 تنبيه 2 — دخول مبكر {sym} | ${price:.4f}", "\n".join([
                        f"⚡ مؤشر WL أعطى دخول والسهم طالع من التجميع",
                        f"📦 تجميع عرضي من {days} {'يوم' if days == 1 else 'أيام'} بين ${d_lo:.4f} و ${d_hi:.4f} ({(d_hi / d_lo - 1) * 100:.1f}%)",
                        f"📊 الحجم {vx:.1f}× | RSI {r_last:.0f}",
                        f"🛑 الوقف: ${price - rk:.4f} ({-rk / price * 100:.1f}%)",
                        f"🎯 الهدف الأول: ${price + rk:.4f}",
                        f"🎯 الهدف الثاني: ${price + 2 * rk:.4f}",
                        "⏳ ننتظر تنبيه 3 يأكد الكسر",
                        "", news_line(news),
                    ] + tail), click=chart(sym), priority=5, tags=["green_circle"])
                    n += 1
    # ===== 🚀 تنبيه 3: كودك يأكد كسر قمة التجميع =====
    if "t2" in rec and "t3" not in rec and t - rec["t2"] <= LINK_T3_AFTER_T2_MIN * 60:
        df = rth.resample("5min", label="left", closed="left").agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        r = ush_analyze(df)
        if r and r["breakout"]:
            base = base or get_base()
            if base and r["price"] > base[1] * 1.001:
                days, d_hi, d_lo = base
                with _lock:
                    rec["t3"] = t
                news = latest_news(yf, sym)
                send(f"🚀 تنبيه 3 — تأكيد الكسر {sym} | ${r['price']:.4f}", "\n".join([
                    f"📊 كسر قمة التجميع ${d_hi:.4f} بشمعة قوية",
                    f"RVOL: {r['rvol']:.2f}x | قوة الشمعة: {r['body']:.2f}% | Bollinger: {'نعم' if r['bollinger'] else 'لا'}",
                    f"🛑 وقف الخسارة: ${r['stop']:.4f}",
                    f"🎯 الهدف الأول: ${r['target1']:.4f}",
                    f"🎯 الهدف الثاني: ${r['target2']:.4f}",
                    f"🎯 الهدف الثالث: ${r['target3']:.4f}",
                    "", news_line(news),
                    "⚠️ إشارة وليست توصية شراء.",
                ] + tail), click=chart(sym), priority=5, tags=["rocket"])
                n += 1
    return n
def line_base(yf, sym):
    """مسار عرضي خط مستقيم: كم يوم (من أمس ورا) أعلى وأقل سعر داخل 6%"""
    long_base_days(yf, sym, 1.0)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    if d is None or d.empty:
        return 0, 0.0, 0.0
    hi, lo, n = 0.0, float("inf"), 0
    for _, r in d.iloc[::-1].iterrows():
        h, l = max(hi, float(r["High"])), min(lo, float(r["Low"]))
        if l <= 0 or (h / l - 1) * 100 > LC_BASE_BAND:
            break
        hi, lo, n = h, l, n + 1
    return n, hi, (lo if n else 0.0)
def check_longcandle(yf, state, sym, d1, now):
    """🕯️ شمعة خضراء طويلة طالعة من تجميع — يرسل وهي تتكوّن"""
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 60 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    d = d1.resample(f"{LC_TF}min", label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    if len(d) < LC_BOX_MIN + 16:
        return 0
    elapsed = (now - d.index[-1].to_pydatetime()).total_seconds()
    if elapsed < 60 or elapsed >= LC_TF * 60:
        return 0                                   # لازم شمعة حية تتكوّن
    lv = d.iloc[-1]
    o, h, l, c, v = (float(lv[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
    if not (LC_MIN_PRICE <= c < MAX_PRICE) or c <= o:
        return 0
    ps = state["pine"].setdefault(sym, {})
    if time.time() - ps.get("lc_t", 0) < LC_COOLDOWN_MIN * 60:
        return 0
    closed = d.iloc[:-1]
    avg_body = max(float(atr(closed, 14).iloc[-1]), c * 0.002)        # متوسط طول الشمعة الكامل
    body = c - o
    if body < avg_body * LC_BODY_X or (c / o - 1) * 100 < LC_MIN_UP:
        return 0
    nz = closed["Volume"][closed["Volume"] > 0].iloc[-26:]
    bvol = float(nz.mean()) if len(nz) >= 8 else 0.0
    pv = v * LC_TF * 60 / elapsed
    if bvol > 0 and v > 0:
        if pv < bvol * LC_VOL_X or pv * c < LC_MIN_DOLLARS:
            return 0
        vol_txt = f"📊 زخم قوي: حجمها {pv / bvol:.1f}× المعتاد — سيولة {pv * c / 1e3:.0f} ألف $"
    else:
        mins = int((d1.index >= d.index[-1]).sum())
        if (c / o - 1) * 100 < LC_PRE_UP or mins < int(elapsed // 60) + 1:
            return 0
        vol_txt = "📊 بريماركت — بدون حجم من ياهو (صفقات كل دقيقة)"
    # 📦 مسار عرضي طويل لعدة أيام، والشمعة طالعة فوق قمته (أول حركة اليوم)
    days, hi, lo = line_base(yf, sym)
    if days < LC_BASE_DAYS or c <= hi:
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[(et.date == now.astimezone(NY).date()) & (d1.index < d.index[-1])]
    if len(tday):
        if float(tday["High"].max()) > hi * 1.01:
            return 0                               # كسر القمة قبل كذا اليوم — مو بداية الحركة
        if float(tday["Close"].iloc[-1]) > float(tday["Open"].iloc[0]) * (1 + LC_MAX_DAY_UP / 100):
            return 0
    with _lock:
        ps["lc_t"] = time.time()
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    stop = min(o, float(lv["Low"])) * 0.99
    risk = max(c - stop, c * 0.005)
    send(f"🕯️ شمعة طويلة كبيرة (15m) من تجميع {sym} | {fp(c)}", "\n".join([
        f"🕯️ شمعة خضراء طويلة: {(c / o - 1) * 100:+.1f}% — جسمها {body / avg_body:.1f}× متوسط طول الشمعة",
        f"📦 طالعة من مسار عرضي {days} أيام بين {fp(lo)} — {fp(hi)} ({(hi / lo - 1) * 100:.1f}%)",
        vol_txt,
        f"💰 السعر: {fp(c)} (فتحت {fp(o)} — لها {int(elapsed)} ثانية)",
        f"🛑 الوقف: {fp(stop)} ({(stop / c - 1) * 100:.1f}%) تحت الشمعة",
        f"🎯 هدف 1: {fp(c + risk)} | هدف 2: {fp(c + 2 * risk)}",
        "", news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=5, tags=["candle"])
    return 1
def build_candidates(yf, state):
    """🌙 قائمة المرشحين: فلوت صغير + منهار + طار قبل + حجم أمس"""
    day = str(datetime.now(NY).date())
    cs = state["hunter"].setdefault("cand", {})
    if cs.get("day") == day and cs.get("list") and cs.get("uv") == 2:
        if not cs.get("links"):                    # نعيد إرسال قائمة اليوم بالأزرار (مرة وحدة)
            cs["links"] = True
            send_cand_list(cs["list"])
        return
    uni = []
    for _ in range(30):
        uni = list(_cache.get("broad") or [])
        if uni:
            break
        time.sleep(10)
    if not uni:
        return
    log(f"🎯 بناء المرشحين من {len(uni)} سهم")
    pre = []
    for k in range(0, len(uni), 200):
        chunk = uni[k:k + 200]
        try:
            data = yf.download(chunk, period="1y", interval="1d", group_by="ticker", auto_adjust=False,
                               progress=False, threads=True)
        except Exception as e:
            log(f"cand dl fail: {e}"); continue
        for sym in chunk:
            try:
                df = (data[sym] if isinstance(data.columns, pd.MultiIndex) else data).dropna()
            except Exception:
                continue
            if len(df) < 60:
                continue
            et_last = df.index[-1].date() if hasattr(df.index[-1], "date") else None
            if str(et_last) == day:
                df = df.iloc[:-1]                  # نستخدم الأيام المكتملة بس
            if len(df) < 60:
                continue
            h, c, v = (df[x].values.astype(float) for x in ("High", "Close", "Volume"))
            pc = c[-1]
            if not (MIN_PRICE <= pc < MAX_PRICE):
                continue
            from_high = (pc / max(h[-250:].max(), 1e-9) - 1) * 100
            prior = any(h[j] / c[j - 1] >= CA_PRIOR_RUN for j in range(max(1, len(c) - 120), len(c)) if c[j - 1] > 0)
            rv = v[-1] / max(float(np.mean(v[-21:-1])), 1)
            score = int(from_high <= CA_FROM_HIGH) + int(prior) + int(rv >= CA_RVOL_PREV)
            if score >= 2:
                pre.append((score, float(rv), sym, {"pc": float(pc), "from_high": float(from_high), "prior": bool(prior), "rv": float(rv)}))
        time.sleep(1)
    pre.sort(key=lambda x: (x[0], x[1]), reverse=True)
    out = []
    for score, rv, sym, info in pre[:150]:
        fl = float_shares(yf, sym)
        if not fl or fl > CA_FLOAT_MAX:
            continue
        score += 1 + int(fl < 10e6) + int(fl < 5e6)    # الفلوت أقوى علامة
        info.update(float=fl, score=int(score))
        out.append((score, rv, sym, info))
    out.sort(key=lambda x: (x[0], x[1]), reverse=True)
    lst = {sym: info for _, _, sym, info in out[:CA_WATCH_N]}
    with _lock:
        keep = cs.get("alerted", {}) if cs.get("day") == day else {}   # ما نكرر تنبيه جا اليوم
        gen = cs.get("gen", {}) if cs.get("day") == day else {}
        cs.clear()
        cs.update(day=day, list=lst, alerted=keep, gen=gen, built=time.time(), links=True, uv=2)
    log(f"🎯 مرشحين: {len(lst)}")
    if not lst:
        return
    send_cand_list(lst)
def send_cand_list(lst):
    """القائمة على رسائل، كل رسالة 3 أسهم ولكل سهم زر يفتح شارته في TradingView"""
    fm = lambda x: f"{x / 1e6:.1f}M"
    items = list(lst.items())[:CA_LIST_N]
    parts = [items[k:k + 3] for k in range(0, len(items), 3)]
    for pi, part in enumerate(parts, 1):
        lines, acts = [], []
        for n, (sym, i) in enumerate(part, (pi - 1) * 3 + 1):
            lines.append(f"{n}. {sym} — {fp(i['pc'])} | {'⭐' * min(i['score'], 6)}\n"
                         f"   🔢 فلوت {fm(i['float'])} | 📉 {i['from_high']:.0f}% عن القمة"
                         + (" | 🔁 طار قبل" if i["prior"] else "") + (f" | 📊 حجم أمس {i['rv']:.1f}×" if i["rv"] >= CA_RVOL_PREV else ""))
            acts.append((f"📈 {sym}", chart(sym)))
        if pi == len(parts):
            lines += ["", f"👀 أراقب {len(lst)} سهم — لو واحد منهم طلع {CA_RUN_UP:.0f}%+ يجيك 🚀",
                      "⚠️ أغلبهم ما بيطيرون — القائمة ترفع الاحتمال بس"]
        send(f"🌙 مرشحين اليوم ({pi}/{len(parts)})", "\n".join(lines), click=acts[0][1], priority=3,
             tags=["crystal_ball"], actions=acts)
def cand_loop(yf, state, stop_at):
    while time.time() < stop_at:
        try:
            build_candidates(yf, state)
        except Exception as e:
            log(f"cand build error: {e}")
        time.sleep(600)
CA_EXIT_ALERT = False   # 🔴 تنبيه "جني ربح — نزل 15% من القمة" موقّف (طلب المستخدم)
GEN_MODE = False  # ملغي (طلب المستخدم) — ⚡ أي سهم (0.70$-5$) يطلع +10% عن إغلاق أمس بنشاط — حتى لو مو من المرشحين
GEN_UP = 10.0
GEN_ACT_MIN = 3
def check_cand(yf, state, sym, d1, now):
    cs = state["hunter"].setdefault("cand", {})
    info = (cs.get("list") or {}).get(sym) or (cs.get("gen") or {}).get(sym)
    if not info:
        return check_gen(yf, state, sym, d1, now) if GEN_MODE else 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == now.astimezone(NY).date()]
    if not len(tday):
        return 0
    p, pc = float(tday["Close"].iloc[-1]), info["pc"]
    chg = (p / pc - 1) * 100
    al = cs.setdefault("alerted", {}).setdefault(sym, {})
    tail = [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    act = int((d1.index > d1.index[-1] - pd.Timedelta(minutes=5)).sum())
    n = 0
    if "run" not in al:
        ok, res = breakout(yf, sym, tday, p) if CA_RUN_ALERT and chg >= CA_RUN_UP and act >= CA_ACT_MIN else (False, 0)
        lok, dol, rv = high_liquidity(yf, sym, tday, now) if ok else (False, 0, 0)
        if ok and lok and clean_candles(tday):
            with _lock:
                al.update(run=time.time(), entry=p, peak=p)
                state["watch"][sym] = time.time()
            find_exchange(yf, sym)
            news = latest_news(yf, sym)
            stop = max(pc * 1.10, p * 0.85)
            send(f"🚀 مرشح يطير — {sym} {chg:+.0f}% | {fp(p)}", "\n".join([
                f"📈 {chg:+.1f}% عن إغلاق أمس {fp(pc)} — وفيه صفقات متواصلة ({act} من آخر 5 دقايق)",
                f"🧱 اخترق المقاومة {fp(res)} — لو رجع تحتها الاختراق فشل",
                liq_line(dol, rv),
                f"🔢 فلوت {info['float'] / 1e6:.1f}M | 📉 {info['from_high']:.0f}% عن القمة"
                + (" | 🔁 طار قبل" if info["prior"] else "") + f" | {'⭐' * min(info['score'], 6)}",
                f"🛑 وقف مقترح: {fp(stop)} ({(stop / p - 1) * 100:.0f}%)",
                f"🎯 يجيك تنبيه لو وصل +100% ({fp(pc * 2)})",
                "⚠️ هالأسهم ترجع بسرعة — جني الربح مهم",
                "", news_line(news),
            ] + tail), click=chart(sym), priority=5, tags=["rocket"])
            n += 1
        return n
    since = tday[tday.index >= pd.Timestamp(al["run"], unit="s", tz="UTC").floor("1min")]
    with _lock:
        al["peak"] = max(al.get("peak", p), float(since["High"].max()) if len(since) else p)   # القمة بعد التنبيه بس
    peak = al["peak"]
    if "double" not in al and p >= pc * 2:
        al["double"] = time.time()
        send(f"🎯 {sym} وصل +100% | {fp(p)}", "\n".join([
            f"💰 من تنبيه 🚀 عند {fp(al['entry'])} ← الحين {fp(p)} ({(p / al['entry'] - 1) * 100:+.0f}%)",
            "💡 فكر تجني جزء من الربح",
        ] + tail), click=chart(sym), priority=5, tags=["dart"])
        n += 1
    if CA_EXIT_ALERT and "exit" not in al and peak > al["entry"] * 1.05 and p <= peak * (1 - CA_TRAIL / 100):
        al["exit"] = time.time()
        send(f"🔴 جني ربح {sym} — نزل {CA_TRAIL:.0f}% من القمة | {fp(p)}", "\n".join([
            f"📉 القمة {fp(peak)} ← الحين {fp(p)}",
            f"💰 من تنبيه 🚀 عند {fp(al['entry'])}: {(p / al['entry'] - 1) * 100:+.0f}% | من القمة: {(p / peak - 1) * 100:.0f}%",
        ] + tail), click=chart(sym), priority=5, tags=["red_circle"])
        n += 1
    return n
BRK_DAYS = 5   # المقاومة = أعلى قمة في آخر 5 أيام (وقمة اليوم قبل آخر 15 دقيقة)
def breakout(yf, sym, tday, p):
    """🧱 اختراق مقاومة: السعر فوق المقاومة الحين، وكان تحتها في آخر 15 دقيقة (أو أول صفقات اليوم)"""
    long_base_days(yf, sym, 1.0)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    r5 = float(d["High"].iloc[-BRK_DAYS:].max()) if d is not None and not d.empty else 0.0
    win = tday[tday.index >= tday.index[-1] - pd.Timedelta(minutes=15)]
    before = tday[tday.index < win.index[0]]
    pre_hi = float(before["High"].max()) if len(before) else 0.0
    res = max(r5, pre_hi)
    if res <= 0 or p <= res * 1.005:
        return False, res
    first = len(before) == 0
    crossed = len(win) > 1 and float(win["Close"].iloc[:-1].min()) <= res
    return (first or crossed), res
LIQ_MIN_DOL = 300_000     # 💵 سيولة اليوم (الجلسة الرسمية) 300 ألف دولار أو أكثر
LIQ_MIN_RVOL = 2.0        # وحجم اليوم ضعف المعتاد أو أكثر
def high_liquidity(yf, sym, tday, now):
    """💵 سيولة عالية اليوم: يرجع (صح/غلط، الدولارات، × المعتاد). في البريماركت ياهو ما يعطي حجم ← نعديه"""
    nny = now.astimezone(NY)
    if nny.hour * 60 + nny.minute < 9 * 60 + 30:
        return True, 0.0, 0.0
    et = tday.index.tz_convert(NY)
    reg = tday[(et.hour * 60 + et.minute) >= 9 * 60 + 30]
    vol = float(reg["Volume"].fillna(0).sum()); dol = float((reg["Volume"].fillna(0) * reg["Close"]).sum())
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    avg = float(dd["Volume"].iloc[-20:].mean()) if dd is not None and not dd.empty else 0.0
    rv = vol / avg if avg > 0 else 0.0
    return (dol >= LIQ_MIN_DOL and rv >= LIQ_MIN_RVOL), dol, rv
CLEAN_MIN_PRESENT = 0.8   # 🕯️ شموع واضحة: صفقات في 80% من الدقايق
CLEAN_MAX_DASH = 0.3      # والشموع "المنقطة" (بدون مدى) أقل من 30%
STRONG_BODY = 3.0         # وفيه شمعة 3 دقايق خضراء جسمها 3%+
def clean_candles(seg, minutes=30):
    """شموع حقيقية مو منقطة: نشاط مستمر + مدى واضح + شمعة صعود قوية"""
    if not len(seg):
        return False
    w = seg[seg.index >= seg.index[-1] - pd.Timedelta(minutes=minutes)]
    span = max((w.index[-1] - w.index[0]).total_seconds() / 60 + 1, 1)
    if len(w) / min(span, minutes) < CLEAN_MIN_PRESENT:
        return False
    rng = (w["High"] - w["Low"]) / w["Close"].clip(lower=1e-9)
    if float((rng < 0.002).mean()) > CLEAN_MAX_DASH:
        return False
    b3 = w.resample("3min").agg({"Open": "first", "Close": "last"}).dropna()
    body = (b3["Close"] / b3["Open"] - 1) * 100
    return bool((body >= STRONG_BODY).any())
def liq_line(dol, rv):
    return f"💵 سيولة اليوم {dol / 1e6:.1f}M$ | الحجم {rv:.1f}× المعتاد" if dol else "💵 بريماركت (الحجم يتأكد بعد الافتتاح)"
def check_gen(yf, state, sym, d1, now):
    """⚡ تنبيه عام: أي سهم يطلع +10% (بري ماركت أو الجلسة) — مرة وحدة باليوم"""
    nny = now.astimezone(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (4 * 60 <= m < 16 * 60):
        return 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    today = nny.date()
    tday = d1[et.date == today]
    prev = d1[(et.date < today) & ((et.hour * 60 + et.minute) < 16 * 60)]
    if not len(tday) or not len(prev):
        return 0
    pc, p = float(prev["Close"].iloc[-1]), float(tday["Close"].iloc[-1])
    if not (MIN_PRICE <= pc <= MAX_PRICE) or pc <= 0:
        return 0
    chg = (p / pc - 1) * 100
    act = int((d1.index > d1.index[-1] - pd.Timedelta(minutes=5)).sum())
    if chg < GEN_UP or act < GEN_ACT_MIN:
        return 0
    ok, res = breakout(yf, sym, tday, p)          # 🧱 بس لما يخترق المقاومة
    if not ok:
        return 0
    lok, dol, rv = high_liquidity(yf, sym, tday, now)
    if not lok or not clean_candles(tday):
        return 0
    cs = state["hunter"].setdefault("cand", {})
    if cs.get("day") != str(today):
        return 0                                   # ننتظر قائمة اليوم تنبني (عشان ما تنمسح التنبيهات)
    fl = float(_cache.get("shares", {}).get(sym) or 0)
    info = {"pc": pc, "float": fl, "from_high": 0.0, "prior": False, "rv": 0.0, "score": 0, "gen": True}
    with _lock:
        if sym in cs.setdefault("gen", {}):
            return 0
        cs["gen"][sym] = info
        cs.setdefault("alerted", {})[sym] = {"run": time.time(), "entry": p, "peak": p}
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    stop = max(pc * 1.02, p * 0.85)
    tail = [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    send(f"⚡ سهم يطلع — {sym} {chg:+.0f}% | {fp(p)}", "\n".join([
        f"📈 {chg:+.1f}% عن إغلاق أمس {fp(pc)} — وفيه صفقات متواصلة ({act} من آخر 5 دقايق)",
        f"🧱 اخترق المقاومة {fp(res)} — لو رجع تحتها الاختراق فشل",
        liq_line(dol, rv),
        (f"🔢 فلوت {fl / 1e6:.1f}M" if fl else "🔢 الفلوت غير معروف") + " | ⚠️ مو من قائمة المرشحين",
        f"🛑 وقف مقترح: {fp(stop)} ({(stop / p - 1) * 100:.0f}%)",
        f"🎯 يجيك تنبيه لو وصل +100% ({fp(pc * 2)})",
        "⚠️ تأكد من السيولة قبل تدخل — بعض هالأسهم ضعيفة التداول",
        "", news_line(news),
    ] + tail), click=chart(sym), priority=5, tags=["zap"])
    return 1
DEM_MODE = True      # 🟢 سهم طار اليوم ورجع لمنطقة الطلب (تصحيح 50%-61.8% من حركة اليوم)
DEM_MIN_RUN = 15.0
WICK_MODE = False    # ✅ ارتد بذيل — موقف (تبسيط: ضرب الوقف 14 من 19 يوم 21/12)
GREEN_MODE = False   # 🟢 و🟢🟢 — موقفة (نفس أسهم 🔻 ونجحت 18%)
MAX_STOP = 7.0       # الوقف بالكثير 7% تحت الدخول
NEG_BLOCK = True     # 📰🔴 خبر سلبي: ما نرسله، بس نمنع تنبيهات الدخول على السهم طول اليوم
DEM_ONLY_GREEN = False  # خطة الأسبوع: ✅ 🔻 🧱 + 🟢 🟢🟢 (وقت السوق بس)
DEM_MIN_BARS = 45    # لازم السهم فيه صفقات في 60 دقيقة اليوم على الأقل
DEM_MAX = 2          # تنبيهين بالكثير لكل سهم باليوم (الثاني بعد ارتداد واضح)   # طار 20%+ عن إغلاق أمس
def check_demand(yf, state, sym, d1, now):
    nny = now.astimezone(NY)
    if nny.weekday() >= 5 or not (4 * 60 <= nny.hour * 60 + nny.minute < 20 * 60):   # بري + جلسة + أفتر
        return 0
    dm = state["hunter"].setdefault("dem", {})
    rec = dm.get(sym)
    if isinstance(rec, str):                       # صيغة قديمة
        rec = dm[sym] = {"day": rec, "n": 1, "t": time.time()}
    if rec and rec.get("day") != str(nny.date()):
        rec = None
    zone_done = bool(rec and rec["n"] >= DEM_MAX)
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == nny.date()]
    prev = d1[(et.date < nny.date()) & ((et.hour * 60 + et.minute) < 16 * 60)]
    if len(tday) < 15 or not len(prev):
        return 0
    pc, p = float(prev["Close"].iloc[-1]), float(tday["Close"].iloc[-1])
    if not (MIN_PRICE <= pc <= MAX_PRICE):
        return 0
    hi_t = tday["High"].idxmax(); hi = float(tday["High"].max())
    _bf = tday[tday.index < hi_t]
    base0 = min(pc, float(_bf["Low"].min()) if len(_bf) else pc)
    if hi < base0 * (1 + DEM_MIN_RUN / 100):          # الطلعة من القاع قبلها (مو بس من إغلاق أمس) — GPRO 24/12
        return 0
    if len(tday) < DEM_MIN_BARS:
        return 0                                   # سهم ميت (صفقات قليلة اليوم) — مو طيران حقيقي
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    if (dd is None or dd.empty or hi <= float(dd["High"].iloc[-BRK_DAYS:].max())) and hi < base0 * 1.4:
        return 0                                   # لازم الطيران يكسر قمة آخر 5 أيام — مو تذبذب عادي
    before, after = tday[tday.index < hi_t], tday[tday.index > hi_t]
    if len(after) < 5 or (tday.index[-1] - hi_t) < pd.Timedelta(minutes=10):
        return 0                                   # لازم يكون صار له تصحيح بعد القمة
    base = min(pc, float(before["Low"].min()) if len(before) else pc)
    rng = hi - base
    z_hi, z_lo, stop = hi - 0.382 * rng, hi - 0.618 * rng, hi - 0.786 * rng
    if float(after["Low"].min()) <= stop:
        return 0
    lok, dol, rv = high_liquidity(yf, sym, tday, now)
    if not lok or (dol < 5_000_000 and not clean_candles(tday[tday.index <= hi_t])):   # سيولة 5M$+ تكفي (XRX 24/12)
        return 0                                   # الطلعة لازم شموع واضحة قوية (مو منقطة)
    w = tday[tday.index >= tday.index[-1] - pd.Timedelta(minutes=15)]
    if len(w) < 10 or float(((w["High"] - w["Low"]) / w["Close"] < 0.002).mean()) > CLEAN_MAX_DASH:
        return 0                                   # والحين فيه تداول حقيقي (مو شموع ميتة)
    t1, t2, t3 = hi - 0.236 * rng, hi, hi + 0.272 * rng
    tail = [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    n = 0 if (DEM_ONLY_GREEN or not WICK_MODE or neg_today(state, sym)) else check_wick(yf, state, sym, tday, nny, pc, hi, z_lo, z_hi, stop, t1, t2, t3, dol, rv, tail)
    n += check_red3(yf, state, sym, tday, nny, pc, hi, rng, t1, t2, t3, dol, rv, tail, hi_t)
    n += check_hammer(state, sym, tday, nny) if HAM_MODE else 0
    if zone_done:
        return n
    # 🟢 ننبه وهو يقرّب من المنطقة (قبل يوصلها الذيل) عشان تلحق تحط أمر شراء محدد
    if not (z_lo * 0.97 <= p <= z_hi * 1.06):
        return n
    second = bool(rec)
    if not GREEN_MODE or neg_today(state, sym) or not (570 <= nny.hour * 60 + nny.minute < 960):
        return n                                   # 🟢 و🟢🟢 وقت السوق الرسمي بس (البريماركت خسران — تحليل الأسبوع)
    if second:                                     # الرجوع الثاني: لازم يكون ارتد من المنطقة بوضوح قبل
        since = tday[tday.index >= pd.Timestamp(rec["t"], unit="s", tz="UTC")]
        if not len(since) or float(since["High"].max()) < z_hi * 1.05:
            return n
    with _lock:
        dm[sym] = {"day": str(nny.date()), "n": (rec["n"] + 1) if rec else 1, "t": time.time()}
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    lim = min(hi - 0.382 * rng, p)                  # 🛒 إحصائية الذيل: الأمر عند 38.2% يتنفذ 66% ويرتد أغلبه
    sl = (hi - 0.618 * rng) * 0.995                 # الوقف تحت 61.8% بشوي
    where = "داخل المنطقة الحين" if p <= z_hi else f"فوق المنطقة بـ {(p / z_hi - 1) * 100:.0f}%"
    title = (f"🟢🟢 {sym} قاع مزدوج على الطلب — حط أمرك | {fp(p)}" if second
             else f"🟢 {sym} يقرّب من الطلب — حط أمرك | {fp(p)}")
    send(title, "\n".join(trade_lines(
        f"📈 طار اليوم من {fp(pc)} إلى {fp(hi)} ({(hi / pc - 1) * 100:+.0f}%) ورجع يصحح — {where}"
        + (" | 🔁 ارتد منها قبل ورجع" if second else ""),
        (hi - 0.5 * rng, hi - 0.382 * rng), [(lim, "كامل")], sl, (t1, t2, t3)) + [
        liq_line(dol, rv),
        "💡 لا تشتري بأمر سوق — حط الأمر المحدد الحين وانتظر الذيل",
        "", news_line(news),
    ] + tail), click=chart(sym), priority=4, tags=["green_circle"])
    return n + 1
SEP = "━━━━━━━━━━━━"
COMPACT = True   # 🛒 شكل مختصر موحّد (طلب المستخدم): دخول + أرخص + وقف + أهداف + طريقة البيع + السبب
ALERT_INFO = {   # شرح كل تنبيه في أول سطر (طلب المستخدم)
    "🔻": "ℹ️ السهم طار والحين نازل لمنطقة الطلب — حط أمر محدد الحين قبل ما يوصل",
    "🧱": "ℹ️ نازل لدعم ارتد منه أكثر من مرة — متوقع يرتد، حط أمر محدد الحين (لا تنتظر الارتداد)",
    "⚡": "ℹ️ شمعة دقيقة قوية بعد هدوء — بداية حركة، أمر محدد على نص الشمعة وبيع بسرعة",
    "🚀": "ℹ️ كسر المقاومة مرتين والأول فشل — الثاني غالباً يكمل، حط أمرك عند المقاومة وانتظره يرجع",
    "🔨": "ℹ️ شمعة ارتداد داخل منطقة الطلب — تأكيد إن الارتداد بدأ",
    "🟩": "ℹ️ شمعة ابتلاعية داخل منطقة الطلب — تأكيد إن الارتداد بدأ",
}
def compact(sym, why, entry, cheap, stop, tg, extra=None, kind="🛒", orders=None):
    """يرجع (العنوان، النص) — نفس الشكل لكل تنبيهات الدخول"""
    nny = datetime.now(NY); m = nny.hour * 60 + nny.minute
    regular = 570 <= m < 960
    pc_ = lambda x: f"{(x / entry - 1) * 100:+.0f}%"
    title = f"{kind} | {sym} | ادخل {fp(entry)} | وقف {fp(stop)}"   # نوع التنبيه في العنوان (طلب المستخدم)
    info = ALERT_INFO.get(kind[:1])
    if orders:   # 🔻 مرتب: أوامر بنسب التنفيذ + أهداف مرقمة (طلب المستخدم 29/12)
        body = ([info] if info else []) + [f"🛒 أمر {i + 1}: {fp(o_)} (يتنفذ {pr_}%)" + (" ← الأقرب لطرف الذيل" if pr_ == 50 else "") for i, (o_, pr_) in enumerate(orders)] + [
            f"🛑 وقف {fp(stop)} ({(stop / (sum(o_ for o_, _ in orders) / len(orders)) - 1) * 100:+.0f}% من متوسط الأوامر)"] + [f"🎯 هدف {i + 1}: {fp(t_)} ({pc_(t_)})" for i, t_ in enumerate(tg)]
    else:
        body = ([info] if info else []) + [f"🛒 ادخل {fp(entry)}" + (f" | أرخص {fp(cheap)}" if cheap and cheap < entry * 0.995 else ""),
            f"🛑 وقف {fp(stop)} ({pc_(stop)})",
            f"🎯 {fp(tg[0])} | {fp(tg[1])} | {fp(tg[2])}"]
    body += [
            "💰 بيع ثلث عند كل هدف" if regular else "💰 بيع نص عند 🎯1 ونص عند 🎯2 (رسوم خارج السوق)",
            f"{why} • {datetime.now(RIYADH).strftime('%H:%M')}"]
    if extra:
        body.append(extra)
    return title, "\n".join(body)
def trade_lines(story, wick, orders, stop, tg):
    """📋 شكل موحّد لكل تنبيهات الدخول (طلب المستخدم: مرتب وما يلخبط)
    orders = [(سعر, "نص"/"ثلث"/"كامل")] — tg = (هدف1, هدف2, هدف3)"""
    avg = sum(px for px, _ in orders) / len(orders)
    nums = ["1️⃣", "2️⃣", "3️⃣"]
    pc_ = lambda x: f"{(x / avg - 1) * 100:+.0f}%"
    L = [story, SEP]
    if wick:
        L.append(f"📍 طرف الذيل المتوقع: {fp(wick[0])} – {fp(wick[1])}")
    if len(orders) == 1:
        L.append(f"🛒 الدخول: {fp(orders[0][0])}" + (" (أمر محدد Limit)" if orders[0][1] != "الحين" else " (الحين)"))
    else:
        L.append("🛒 الدخول (أوامر محددة Limit): " + "  ".join(f"{nums[i]} {fp(px)} ({pt})" for i, (px, pt) in enumerate(orders)))
    L.append(f"🛑 الوقف: {fp(stop)} ({pc_(stop)})")
    L.append("🎯 الأهداف — بيع ثلث عند كل هدف:")
    L.append("   " + "  ".join(f"{nums[i]} {fp(t)} ({pc_(t)})" for i, t in enumerate(tg)))
    L.append("🔒 بعد الهدف 1 ارفع الوقف لسعر دخولك")
    L.append(SEP)
    return L
RED3_N = 3            # 🔻 3 شموع 3د حمراء متتالية بعد الطلعة، رايحة لمنطقة الطلب
RED3_MAX = 3   # 🔻 لين الرجوع الثالث (إحصائية 3 أشهر: الثاني والثالث نجاح 67%)
RED_FAST_DROP = 4.0   # أو شمعة/شمعتين حمراء نزلت 4%+
def neg_today(state, sym):
    return NEG_BLOCK and state.get("neg", {}).get(sym) == str(datetime.now(NY).date())
def check_red3(yf, state, sym, tday, nny, pc, hi, rng, t1, t2, t3, dol, rv, tail, hi_t):
    """🔻 الطلعة خلصت ونزلت 3 شموع حمراء رايحة للطلب — حط أوامرك المحددة الحين (قبل الذيل)"""
    if neg_today(state, sym):
        return 0
    _, b = to_bars(tday[tday.index >= hi_t])
    i = -1 if b.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2
    if len(b) < RED3_N + (1 if i == -2 else 0):
        return 0
    closed = b.iloc[:len(b) + i + 1]
    p = float(tday["Close"].iloc[-1])
    l1, l2, l3 = hi - 0.382 * rng, hi - 0.5 * rng, hi - 0.618 * rng
    cheap_, stop_ = max(l2, l1 * 0.96), max(l3 * 0.995, l1 * (1 - MAX_STOP / 100))
    near = stop_ < p and cheap_ * 0.99 <= p <= l1 * 1.03   # داخل المنطقة أو على بابها (XRX/GPRO 24/12) — نرسل بدون شرط الشموع الحمرا
    k = 0                                          # كم شمعة حمراء متتالية في الآخر
    while k < min(RED3_N, len(closed)) and float(closed["Close"].iloc[-1 - k]) < float(closed["Open"].iloc[-1 - k]):
        k += 1
    if not near:
        if k == 0:
            return 0
        drop = (float(closed["Close"].iloc[-1]) / float(closed["Open"].iloc[-k]) - 1) * 100
        if not (k >= RED3_N or drop <= -RED_FAST_DROP):
            return 0                               # 3 شموع حمراء، أو شمعة/شمعتين نزلوا بقوة
        bt = b.index[i]
        if pd.Timestamp(nny) - (bt + pd.Timedelta(minutes=BAR_MIN)) > pd.Timedelta(minutes=4):
            return 0
        if not (l1 < p <= l1 * 1.12):
            return 0                               # لازم يكون فوق المنطقة ورايح لها
    # 🥇/⭐ رقم الرجوع للمنطقة: كل لمسة لـ 38.2% ثم ارتداد +5% فوقها = رجوع مكتمل (طلب المستخدم 29/12)
    touches, armed = 0, True
    for _lo, _hi in zip(tday.loc[tday.index > hi_t, "Low"].astype(float), tday.loc[tday.index > hi_t, "High"].astype(float)):
        if armed and _lo <= l1:
            touches += 1; armed = False
        elif not armed and _hi >= l1 * 1.05:
            armed = True
    tn = touches + 1 if armed else max(touches, 1)   # رقم الرجوع اللي جاي (أو اللي هو فيه الحين)
    rd = state["hunter"].setdefault("red3", {})
    rec = rd.get(sym)
    if rec and rec.get("day") != str(nny.date()):
        rec = None
    if rec and hi > rec.get("hi", hi) * 1.01:
        rec = None                                 # قمة جديدة = منطقة طلب جديدة: العدّ يبدأ من جديد (SEED 29/12)
    if tn > RED3_MAX or (rec and (rec["n"] >= RED3_MAX or rec.get("tn", 0) >= tn)):
        return 0                                   # تنبيه واحد لكل رجوع
    with _lock:
        rd[sym] = {"day": str(nny.date()), "n": (rec["n"] + 1) if rec else 1, "t": time.time(), "tn": tn, "hi": hi,
                   "lv": [l1, max(l2, l1 * 0.96), max(l3 * 0.995, l1 * (1 - MAX_STOP / 100)), t1, t2, t3]}
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    sl = max(l3 * 0.995, l1 * (1 - MAX_STOP / 100))  # تحت 61.8% بشوي — وبالكثير 7%
    if COMPACT:
        tag = "🥇 رجوع أول" if tn == 1 else ("⭐ رجوع ثاني" if tn == 2 else "⭐ رجوع ثالث")
        tip = ("🥇 رجوع أول — نصها تكسر المنطقة: ادخل بكمية صغيرة" if tn == 1
               else "⭐ ارتد من المنطقة قبل ورجع — الأقوى (نجاح 67%): كميتك الكاملة، وإذا كسر الوقف اطلع فوراً")
        reg_ = 570 <= nny.hour * 60 + nny.minute < 960   # 📍 طرف الذيل: إحصائية 3 أشهر (2175 سهم) — البري ينزل أعمق من الرسمي
        wl = [(0.382, 69), (0.5, 50), (0.618, 29)] if reg_ else [(0.5, 75), (0.667, 50), (0.786, 37)]
        ords = [(hi - f_ * rng, pr) for f_, pr in wl]
        sl = min(sl, ords[-1][0] * 0.97)           # الوقف تحت آخر أمر (ما يصير فوق أوامرك)
        title, body = compact(sym, ("📍 داخل المنطقة الحين • " if p <= l1 * 1.005 else "") + f"طلب • طار {(hi / pc - 1) * 100:+.0f}% • {'السوق الرسمي' if reg_ else 'البري' if nny.hour < 12 else 'الأفتر'}",
                              ords[0][0], None, sl, (t1, t2, t3), extra=tip, kind=f"🔻 نازل لمنطقة الطلب {tag}", orders=ords)
        if l1 < 1 and not (570 <= nny.hour * 60 + nny.minute < 960):
            with _lock:                            # تحت 1$ خارج السوق: عوائد ما تسمح — نحفظه لقائمة 5:25 (طلب المستخدم 29/12)
                SUB1_HELD[sym] = {"day": str(nny.date()), "l1": l1, "cheap": max(l2, l1 * 0.96), "sl": sl, "tg": (t1, t2, t3), "tag": tag}
            log(f"🔻 {sym} تحت 1$ خارج السوق — محفوظ لقائمة 5:25")
            return 1
        send(title, body, click=chart(sym), priority=5, tags=[])
        return 1
    send(f"🔻 {sym} نازل للطلب — حط أوامرك | {fp(p)}", "\n".join(trade_lines(
        f"📈 طار اليوم من {fp(pc)} إلى {fp(hi)} ({(hi / pc - 1) * 100:+.0f}%) والحين نازل {'شمعة' if k == 1 else ('شمعتين' if k == 2 else f'{k} شموع')} ({drop:.0f}%)",
        (l2, l1), [(l1, "كامل")], sl, (t1, t2, t3)) + [
        liq_line(dol, rv),
        "💡 حط الأمر الحين — الذيل ينزل له وينفّذ لحاله",
    ] + tail), click=chart(sym), priority=5, tags=["small_red_triangle_down"])
    return 1
HAM_MODE = False      # 🔨 (موقوف بطلب المستخدم) تأكيد: مطرقة أو ابتلاعية شرائية داخل منطقة طلب 🔻 (طلب المستخدم)
def check_hammer(state, sym, tday, nny):
    rec = state["hunter"].get("red3", {}).get(sym)
    if not rec or rec.get("day") != str(nny.date()) or not rec.get("lv") or neg_today(state, sym):
        return 0
    hm = state["hunter"].setdefault("hammer", {})
    if hm.get(sym) == str(nny.date()):
        return 0
    l1, l2, sl, t1, t2, t3 = rec["lv"]
    _, b = to_bars(tday)
    if len(b) < 4:
        return 0
    i = -1 if b.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2
    if len(b) + i < 2:
        return 0
    bt = b.index[i]
    if pd.Timestamp(nny) - (bt + pd.Timedelta(minutes=BAR_MIN)) > pd.Timedelta(minutes=4):
        return 0
    bar, prv = b.iloc[i], b.iloc[i - 1]
    o, h, l, c = (float(bar[k]) for k in ("Open", "High", "Low", "Close"))
    rg = h - l; body = abs(c - o)
    if rg <= 0 or not (sl < l <= l1 * 1.01) or c < l2 * 0.99:
        return 0                                    # لازم الذيل داخل منطقة الطلب وما كسر الوقف
    lower = min(o, c) - l; upper = h - max(o, c)
    hammer = lower >= 2 * max(body, rg * 0.05) and upper <= 0.3 * rg and c >= l + 0.6 * rg
    po, pc_ = float(prv["Open"]), float(prv["Close"])
    engulf = pc_ < po and c > o and c >= po and o <= pc_
    if not (hammer or engulf):
        return 0
    m = nny.hour * 60 + nny.minute
    vv = b["Volume"].iloc[max(0, len(b) + i - 10):len(b) + i]
    if 570 <= m < 960 and len(vv) >= 3 and vv.mean() > 0 and float(bar["Volume"]) < vv.mean():
        return 0                                    # وقت السوق: الحجم لازم أعلى من المعتاد
    with _lock:
        hm[sym] = str(nny.date())
    entry = min(c, l1)
    stop = max(min(l * 0.995, sl), entry * (1 - MAX_STOP / 100))
    kind = "🔨 مطرقة في المنطقة" if hammer else "🟩 ابتلاعية في المنطقة"
    title, body_txt = compact(sym, f"{kind} — تأكيد قوي على طرف الذيل", entry, None, stop, (t1, t2, t3),
                              f"🕯️ ذيل الشمعة {fp(l)} داخل منطقة الطلب ({fp(l2)}–{fp(l1)})", kind=kind)
    send(title, body_txt, click=chart(sym), priority=5, tags=[])
    return 1
WICK_MAX = 2          # ✅ تنبيه ذيل الارتداد: مرتين بالكثير لكل سهم باليوم
WICK_MIN_RANGE = 1.5  # مدى الشمعة 1.5%+ (شمعة واضحة)
def check_wick(yf, state, sym, tday, nny, pc, hi, z_lo, z_hi, stop, t1, t2, t3, dol, rv, tail):
    """✅ شمعة 3 دقايق مقفلة: ذيلها نزل لمنطقة الطلب ورجع، وقفلت فوق — هذي لحظة الدخول"""
    _, b = to_bars(tday)
    if len(b) < 3:
        return 0
    i = -1 if b.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2   # آخر شمعة مقفلة
    bar, bt = b.iloc[i], b.index[i]
    if pd.Timestamp(nny) - (bt + pd.Timedelta(minutes=BAR_MIN)) > pd.Timedelta(minutes=4):
        return 0                                   # الشمعة قديمة
    o, h, l, c = (float(bar[k]) for k in ("Open", "High", "Low", "Close"))
    rg = h - l
    if rg <= 0 or rg / c * 100 < WICK_MIN_RANGE:
        return 0
    lower = min(o, c) - l
    if not (stop < l <= z_hi * 1.01 and lower >= 0.5 * rg and c >= l + 0.6 * rg and c >= z_lo and c >= o * 0.995):
        return 0
    wk = state["hunter"].setdefault("wick", {})
    rec = wk.get(sym)
    if rec and rec.get("day") != str(nny.date()):
        rec = None
    key = str(bt)
    if rec and (rec["n"] >= WICK_MAX or rec.get("bar") == key):
        return 0
    with _lock:
        wk[sym] = {"day": str(nny.date()), "n": (rec["n"] + 1) if rec else 1, "bar": key}
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    sl = l * 0.99
    order = z_hi                                   # أمر 🔻 عند 38.2%
    if l > order:
        oline = f"⚠️ ارتد فوق أمرك المتوقع ({fp(order)}) بـ {(l / order - 1) * 100:.1f}% — أمرك ما راح يتنفذ: ألغه وادخل الحين"
    else:
        oline = f"✅ الذيل وصل أمرك المتوقع ({fp(order)}) — لو حاطه فأنت داخل، لا تدخل مرة ثانية"
    send(f"✅ {sym} ارتد بذيل — ادخل الحين | {fp(c)}", "\n".join(trade_lines(
        f"🕯️ نزل بذيل لين {fp(l)} (منطقة الطلب {fp(z_lo)} – {fp(z_hi)}) ورجع قفل {fp(c)}\n{oline}",
        None, [(c, "الحين")], sl, (t1, t2, t3)) + [
        liq_line(dol, rv),
    ] + tail), click=chart(sym), priority=5, tags=["white_check_mark"])
    return 1
SUP_MODE = False       # ملغي (طلب المستخدم) — 🧲 السهم وصل أقل نقطة (قاع جديد) أو أقل قاع سابق (6 شهور) — بدون شروط
SUP_DAY_CAP = 60       # حماية ntfy: 60 تنبيه 🧲 باليوم بالكثير
STOP_QUIET = 15        # ✋ ما سوّى قاع جديد من 15 دقيقة
STOP_BOUNCE = 2.0      # وطلع 2%+ من أقل نقطة
def check_stopping(yf, state, sym, d1, now, nny, done):
    """✋ السهم اللي جاه 🧲 بدأ يوقف: ما سوّى قاع جديد من 15 دقيقة + ارتد 2% + آخر شمعة 3د خضراء"""
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    since = d1[d1.index >= pd.Timestamp(done.get("t", 0), unit="s", tz="UTC") - pd.Timedelta(minutes=5)]
    since = since[since.index.tz_convert(NY).date == nny.date()]
    if len(since) < 10:
        return 0
    lo = float(since["Low"].min()); lo_t = since["Low"].idxmin()
    p = float(since["Close"].iloc[-1])
    if since.index[-1] - lo_t < pd.Timedelta(minutes=STOP_QUIET) or p < lo * (1 + STOP_BOUNCE / 100):
        return 0
    _, b3 = to_bars(since)
    i = -1 if b3.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2
    if len(b3) < 2 or not float(b3["Close"].iloc[i]) > float(b3["Open"].iloc[i]):
        return 0
    sp = state["hunter"]["sup"]
    with _lock:
        done["k"].append("stop"); sp[sym] = done
        state["watch"][sym] = time.time()
    stop = lo * 0.97
    t1, t2, t3 = p * 1.08, p * 1.15, p * 1.30
    pct = lambda x: f"{(x / p - 1) * 100:+.0f}%"
    mins = int((since.index[-1] - lo_t).total_seconds() // 60)
    send(f"✋ {sym} بدأ يوقف عند القاع | {fp(p)}", "\n".join([
        f"🧱 أقل نقطة {fp(lo)} — وما سوّى قاع جديد من {mins} دقيقة",
        f"📈 ارتد {(p / lo - 1) * 100:.1f}% من القاع، وآخر شمعة 3د خضراء",
        f"🛒 دخول: {fp(p)} (أو النص الثاني لو دخلت مع 🧲)",
        f"🛑 الوقف: تحت أقل نقطة {fp(stop)} ({(stop / p - 1) * 100:.0f}%)",
        f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
        "⚠️ التوقف مو ضمان ارتداد — لو كسر أقل نقطة اطلع",
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=5, tags=["raised_hand"])
    return 1
PLIQ_BODY = 3.0        # 💧 بالسعر: شمعة 3د خضراء جسمها 3%+ تكسر قمم آخر 3 شموع
def check_price_liq(yf, state, sym, d1, now, nny, done):
    """💧 خارج الجلسة (ما فيه حجم من ياهو): ارتداد قوي بالسعر من القاع بعد 🧲"""
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    since = d1[d1.index >= pd.Timestamp(done.get("t", 0), unit="s", tz="UTC") - pd.Timedelta(minutes=5)]
    since = since[since.index.tz_convert(NY).date == nny.date()]
    if len(since) < 6:
        return 0
    _, b3 = to_bars(since)
    i = -1 if b3.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2
    if len(b3) < 5:
        return 0
    c = b3.iloc[i]; prev3 = b3.iloc[i - 3:i] if i == -1 else b3.iloc[i - 3:i]
    body = (float(c["Close"]) / float(c["Open"]) - 1) * 100
    if body < PLIQ_BODY or float(c["Close"]) <= float(prev3["High"].max()):
        return 0
    bt = b3.index[i]
    act = int(((since.index >= bt) & (since.index < bt + pd.Timedelta(minutes=BAR_MIN))).sum())
    if act < 2:
        return 0                                   # لازم صفقات في دقيقتين من الثلاث (مو صفقة وحدة)
    lo = float(since["Low"].min()); p = float(c["Close"])
    sp = state["hunter"]["sup"]
    with _lock:
        done["k"].append("pliq"); sp[sym] = done
        state["watch"][sym] = time.time()
    stop = lo * 0.97
    t1, t2, t3 = p * 1.08, p * 1.15, p * 1.30
    pct = lambda x: f"{(x / p - 1) * 100:+.0f}%"
    send(f"💧 {sym} ارتداد قوي من القاع (بالسعر) | {fp(p)}", "\n".join([
        f"🕯️ شمعة 3د خضراء +{body:.1f}% كسرت قمم آخر 3 شموع — من القاع {fp(lo)}",
        f"🛒 دخول: {fp(p)} (النص الثاني لو دخلت مع 🧲)",
        f"🛑 الوقف: تحت أقل نقطة {fp(stop)} ({(stop / p - 1) * 100:.0f}%)",
        f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
        f"⚠️ {session_name()}: الحجم ما يتأكد (ياهو ما يعطيه) — التداول قليل، استخدم أمر محدد",
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=5, tags=["droplet"])
    return 1
def check_support(yf, state, sym, d1, now):
    nny = now.astimezone(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (4 * 60 <= m < 20 * 60):
        return 0
    sp = state["hunter"].setdefault("sup", {})
    done = sp.get(sym) if isinstance(sp.get(sym), dict) and sp[sym].get("day") == str(nny.date()) else {"day": str(nny.date()), "k": []}
    if done["k"] and "stop" not in done["k"]:
        n = check_stopping(yf, state, sym, d1, now, nny, done)   # ✋ بعد 🧲: ننتظر يبدأ يوقف
        if n:
            return n
    if done["k"] and "pliq" not in done["k"] and not (9 * 60 + 30 <= m < 16 * 60):
        n = check_price_liq(yf, state, sym, d1, now, nny, done)  # 💧 بالسعر (بري/أفتر: ما فيه حجم)
        if n:
            return n
    if len([k for k in done["k"] if k != "stop"]) >= 2:
        return 0
    if sp.get("_cnt", {}).get("day") == str(nny.date()) and sp["_cnt"]["n"] >= SUP_DAY_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == nny.date()]
    prev = d1[(et.date < nny.date()) & ((et.hour * 60 + et.minute) < 960)]
    if len(tday) < 5 or not len(prev):
        return 0
    p, pc = float(tday["Close"].iloc[-1]), float(prev["Close"].iloc[-1])
    if not (MIN_PRICE <= pc <= MAX_PRICE) or p > float(prev["Low"].min()) * 1.10:
        return 0                                   # (فحص سريع للسرعة: بعيد عن القيعان)
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    if dd is None or len(dd) < 10:
        return 0
    lows = dd["Low"].astype(float)
    old_low = float(lows.min())                    # أقل قاع سابق (آخر 6 شهور)
    old_day = lows.idxmin()
    t_low = float(tday["Low"].min())
    new_low = t_low < old_low                      # 🆕 أقل نقطة وصلها (قاع جديد)
    kind = "new" if new_low else "old"
    if kind in done["k"]:
        return 0                                   # كل نوع مرة وحدة باليوم
    if new_low:
        if p > t_low * 1.01:
            return 0                               # لازم يكون عند أقل نقطة الحين
    elif not (p <= old_low * 1.02):
        return 0                                   # لازم عند أقل قاع سابق (±2%)
    with _lock:
        done["k"].append(kind); done["t"] = time.time(); sp[sym] = done
        c = sp.get("_cnt") if sp.get("_cnt", {}).get("day") == str(nny.date()) else {"day": str(nny.date()), "n": 0}
        c["n"] += 1; sp["_cnt"] = c
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    top = float(dd["High"].max())
    base = min(old_low, t_low)
    lim = p
    stop = base * 0.95
    t1, t2, t3 = lim * 1.08, lim * 1.15, lim * 1.30
    pct = lambda x: f"{(x / lim - 1) * 100:+.0f}%"
    reg = tday[(tday.index.tz_convert(NY).hour * 60 + tday.index.tz_convert(NY).minute) >= 570]
    dol = float((reg["Volume"].fillna(0) * reg["Close"]).sum())
    send(f"🧲 {sym} {'وصل أقل نقطة — قاع جديد' if new_low else 'وصل أقل قاع سابق'} | {fp(p)}", "\n".join([
        (f"🆕 أقل نقطة اليوم {fp(t_low)} — كسر أقل قاع سابق {fp(old_low)} ({old_day.strftime('%m/%d')})" if new_low
         else f"🧱 أقل قاع سابق: {fp(old_low)} (يوم {old_day.strftime('%m/%d')}) — السعر عنده الحين"),
        f"📉 نازل {(1 - p / top) * 100:.0f}% من قمة 6 شهور ({fp(top)}) | سيولة اليوم {dol / 1e6:.2f}M$",
        f"🛒 نص الكمية: أمر محدد (Limit) {fp(lim)} — أو أقل بشوي لطرف الذيل",
        f"🛑 الوقف: لو قفلت شمعة تحت {fp(stop)} ({(stop / lim - 1) * 100:.0f}%)",
        f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
        "💡 النص الثاني لما يجيك 💧 | ولو ما تحرك خلال 45 دقيقة اطلع",
        "", news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=4, tags=["magnet"])
    return 1
END_MODE = False       # ملغي (طلب المستخدم) — 🔚 نهاية النزول: أول قاع بعد نزول قوي (قبل ما يروح عرضي)
END_DROP = 8.0         # نزل 8%+ من قمة اليوم
END_MIN_MIN = 30       # النزول أخذ 30 دقيقة+ (موجة نزول، مو شمعة وحدة)
END_DAY_CAP = 40
def check_dropend(yf, state, sym, d1, now):
    nny = now.astimezone(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (4 * 60 <= m < 20 * 60):
        return 0
    ed = state["hunter"].setdefault("dropend", {})
    if ed.get(sym) == str(nny.date()):
        return 0                                   # أول قاع بس — مرة وحدة باليوم
    if ed.get("_cnt", {}).get("day") == str(nny.date()) and ed["_cnt"]["n"] >= END_DAY_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == nny.date()]
    prev = d1[(et.date < nny.date()) & ((et.hour * 60 + et.minute) < 960)]
    if len(tday) < 30 or not len(prev):
        return 0
    pc = float(prev["Close"].iloc[-1])
    if not (MIN_PRICE <= pc <= MAX_PRICE):
        return 0
    hi_t = tday["High"].idxmax(); hi = float(tday["High"].max())
    after = tday[tday.index > hi_t]
    if len(after) < 10:
        return 0
    lo_t = after["Low"].idxmin(); lo = float(after["Low"].min())
    drop = (1 - lo / hi) * 100
    if drop < END_DROP or (lo_t - hi_t) < pd.Timedelta(minutes=END_MIN_MIN):
        return 0
    # القاع توه صاير (آخر 3-9 دقايق) والسعر عنده — لحظة الوقوف الأولى
    age = (tday.index[-1] - lo_t).total_seconds() / 60
    p = float(tday["Close"].iloc[-1])
    if not (3 <= age <= 9) or p > lo * 1.015:
        return 0
    _, b3 = to_bars(tday)
    i = -1 if b3.index[-1] + pd.Timedelta(minutes=BAR_MIN) <= pd.Timestamp(nny) else -2
    if len(b3) < 3:
        return 0
    c0 = b3.iloc[i]
    rg = float(c0["High"] - c0["Low"])
    if float(c0["Low"]) < lo * 0.999 and not (float(c0["Close"]) >= float(c0["Low"]) + 0.5 * rg):
        return 0                                   # آخر شمعة لسه تسوّي قاع وتقفل تحت — ما وقف
    w = tday[tday.index >= tday.index[-1] - pd.Timedelta(minutes=10)]
    if len(w) < 6:
        return 0                                   # تداول حقيقي (مو شموع متقطعة)
    with _lock:
        ed[sym] = str(nny.date())
        c = ed.get("_cnt") if ed.get("_cnt", {}).get("day") == str(nny.date()) else {"day": str(nny.date()), "n": 0}
        c["n"] += 1; ed["_cnt"] = c
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    stop = lo * 0.98
    t1 = lo + 0.382 * (hi - lo); t2 = lo + 0.5 * (hi - lo); t3 = hi
    pct = lambda x: f"{(x / p - 1) * 100:+.0f}%"
    mins = int((lo_t - hi_t).total_seconds() // 60)
    send(f"🔚 {sym} نهاية النزول — أول قاع | {fp(p)}", "\n".join([
        f"📉 نزل {drop:.0f}% من قمة اليوم {fp(hi)} إلى {fp(lo)} خلال {mins} دقيقة",
        f"⏸️ ما سوّى قاع جديد من {int(age)} دقايق — هذي أول وقفة (قبل ما يروح عرضي)",
        f"🛒 دخول: {fp(p)} — أو أمر محدد عند {fp(lo * 1.003)}",
        f"🛑 الوقف: تحت القاع {fp(stop)} ({(stop / p - 1) * 100:.0f}%)",
        f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
        "⚠️ أول قاع ممكن ينكسر — لو قفلت شمعة تحته اطلع",
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=4, tags=["end"])
    return 1
SW_MODE = True         # 🧱 نازل لدعم قوي (ارتد منه مرتين+) — حط أوامرك قبل الذيل
SW_MIN_TOUCH = 2
SW_DAY_CAP = 15
def check_supwick(yf, state, sym, d1, now):
    nny = now.astimezone(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (4 * 60 <= m < 20 * 60) or neg_today(state, sym):
        return 0
    sw = state["hunter"].setdefault("supw", {})
    if sw.get(sym) == str(nny.date()):
        return 0
    if sw.get("_cnt", {}).get("day") == str(nny.date()) and sw["_cnt"]["n"] >= SW_DAY_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == nny.date()]
    prev = d1[(et.date < nny.date()) & ((et.hour * 60 + et.minute) < 960)]
    if len(tday) < 20 or not len(prev):
        return 0
    p, pc = float(tday["Close"].iloc[-1]), float(prev["Close"].iloc[-1])
    if not (MIN_PRICE <= pc <= MAX_PRICE) or p > float(prev["Low"].min()) * 1.12:
        return 0                                   # فحص سريع: بعيد عن القيعان القريبة
    w15 = tday[tday.index >= tday.index[-1] - pd.Timedelta(minutes=15)]
    if len(w15) < 7 or p > float(w15["Close"].max()) * 0.985:
        return 0                                   # لازم نازل الحين وفيه تداول
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    if dd is None or len(dd) < 20:
        return 0
    lows = dd["Low"].astype(float).iloc[-20:]
    t_low = float(tday["Low"].min())
    cands = [(float(lows.iloc[-5:].min()), "قاع آخر 5 أيام"), (float(lows.iloc[-1]), "قاع أمس")]
    best = None
    for lvl, nm in cands:
        if lvl <= 0 or not (lvl * 1.015 <= p <= lvl * 1.07) or t_low < lvl * 0.97:
            continue                               # لازم فوق الدعم بـ 1.5%-5% وما انكسر اليوم
        touches = int(((lows >= lvl * 0.98) & (lows <= lvl * 1.02)).sum())
        if touches >= SW_MIN_TOUCH and (best is None or touches > best[2]):
            best = (lvl, nm, touches)
    if not best:
        return 0
    lvl, nm, touches = best
    lok, dol, rv = high_liquidity(yf, sym, tday, now)
    if not lok:
        return 0
    with _lock:
        sw[sym] = str(nny.date())
        c = sw.get("_cnt") if sw.get("_cnt", {}).get("day") == str(nny.date()) else {"day": str(nny.date()), "n": 0}
        c["n"] += 1; sw["_cnt"] = c
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    o1, o2 = min(lvl * 1.035, p * 0.99), lvl * 1.005   # إحصائية 22/12: الذيل يرتد قبل الدعم بـ ~3.8%
    avg = (o1 + o2) / 2
    stop = max(lvl * 0.97, o1 * (1 - MAX_STOP / 100))
    hi5 = float(dd["High"].astype(float).iloc[-5:].max())
    t1, t2 = avg * 1.06, avg * 1.12
    t3 = hi5 if hi5 > t2 * 1.03 else avg * 1.20
    if COMPACT:
        title, body = compact(sym, f"دعم {fp(lvl)} (ارتد منه {touches} مرات)", o1, o2, stop, (t1, t2, t3), kind="🧱 ارتداد من الدعم")
        send(title, body, click=chart(sym), priority=4, tags=[])
        return 1
    send(f"🧱 {sym} نازل لدعم قوي — حط أوامرك | {fp(p)}", "\n".join(trade_lines(
        f"🧱 الدعم {fp(lvl)} ({nm}) ارتد منه {touches} مرات — السهم فوقه بـ {(p / lvl - 1) * 100:.1f}% ونازل",
        (o2, o1), [(o1, "كامل")], stop, (t1, t2, t3)) + [
        liq_line(dol, rv),
        "", news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=4, tags=["bricks"])
    return 1
AHM_MODE = False       # 🌆 سهم يتحرك في الأفتر ماركت الحين (طلب المستخدم) + طرف الذيل المتوقع
AHM_LEVELS = (15, 30, 50)
AHM_MIN_DOL = 100_000
AHM_DAY_CAP = 25
def check_ahmove(yf, state, sym, d1, now):
    nny = now.astimezone(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (16 * 60 <= m < 20 * 60):
        return 0
    d1 = d1.dropna(subset=["Close"])
    if not len(d1) or now - d1.index[-1].to_pydatetime() > timedelta(minutes=5):
        return 0
    et = d1.index.tz_convert(NY)
    mm = et.hour * 60 + et.minute
    today = et.date == nny.date()
    reg = d1[today & (mm >= 570) & (mm < 960)]
    ah = d1[today & (mm >= 960)]
    if not len(reg) or len(ah) < 2:
        return 0
    rc = float(reg["Close"].iloc[-1]); p = float(ah["Close"].iloc[-1])
    if not (MIN_PRICE <= rc <= MAX_PRICE):
        return 0
    chg = (p / rc - 1) * 100
    lv = [x for x in AHM_LEVELS if chg >= x]
    if not lv:
        return 0
    st = state["hunter"].setdefault("ahm", {})
    day = str(nny.date())
    rec = st.get(sym) if (st.get(sym) or {}).get("day") == day else {"day": day, "lv": 0}
    if lv[-1] <= rec["lv"]:
        return 0
    cnt = st.get("_cnt") if (st.get("_cnt") or {}).get("day") == day else {"day": day, "n": 0}
    if cnt["n"] >= AHM_DAY_CAP:
        return 0
    dol = float((ah["Close"] * ah["Volume"]).sum())
    rdol = float((reg["Close"] * reg["Volume"]).sum())
    if dol <= 0:                                   # ياهو ما يعطي حجم الأفتر غالباً ← نعتمد سيولة اليوم + عدد الشموع
        if rdol < 300_000 or len(ah) < 4:
            return 0
    elif dol < AHM_MIN_DOL:
        return 0
    hi = float(ah["High"].max())
    base = min(rc, float(ah.loc[:ah["High"].idxmax(), "Low"].min()))
    rng = hi - base
    w1, w2 = hi - rng * 0.5, hi - rng * 0.618          # طرف الذيل المتوقع
    stop = w2 * 0.95
    t1, t2, t3 = hi, hi + rng * 0.272, hi + rng * 0.618
    avg = (w1 + w2) / 2
    pct = lambda x: f"{(x / avg - 1) * 100:+.0f}%"
    with _lock:
        rec["lv"] = lv[-1]; st[sym] = rec
        cnt["n"] += 1; st["_cnt"] = cnt
        state["watch"][sym] = time.time()
    news = latest_news(yf, sym)
    send(f"🌆 {sym} يتحرك في الأفتر ماركت +{chg:.0f}% | {fp(p)}", "\n".join([
        f"📈 إغلاق السوق {fp(rc)} ← الحين {fp(p)} (+{chg:.0f}%) | أعلى {fp(hi)} (+{(hi / rc - 1) * 100:.0f}%)",
        (f"💵 سيولة الأفتر: {dol / 1e3:,.0f} ألف$" if dol > 0 else f"💵 سيولة اليوم: {rdol / 1e3:,.0f} ألف$ | {len(ah)} شمعة في الأفتر"),
        f"📍 طرف الذيل المتوقع لو صحّح: {fp(w2)} - {fp(w1)}",
        f"🛒 أوامر محددة (Limit): 1️⃣ {fp(w1)} (نص)  2️⃣ {fp(w2)} (نص) ← طرف الذيل",
        f"🛑 الوقف: {fp(stop)} ({(stop / avg - 1) * 100:.0f}%)",
        f"🎯 الأهداف: {fp(t1)} ({pct(t1)}) | {fp(t2)} ({pct(t2)}) | {fp(t3)} ({pct(t3)})",
        "💡 لا تطارده فوق — حط أوامرك تحت وانتظر الذيل",
        "", news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — أفتر ماركت",
    ]), click=chart(sym), priority=4, tags=["city_sunset"])
    return 1
ONLY_WIN_DAYS = set()   # 🔻+🧱 بس (الإشارات اللي كسبت) — طلب المستخدم لليوم بس
def only_win():
    return str(datetime.now(NY).date()) in ONLY_WIN_DAYS
LAUNCH_MODE = True     # ⚡ شمعة انطلاق دقيقة (تجربة — طلب المستخدم): بعد هدوء، شمعة خضرا 5%+ تقفل قرب قمتها
LAUNCH_MIN = 5.0       # ⚡ الشمعة لازم +5% أو أكثر (رجّعناه من 8% — طلب المستخدم 30/12)
LAUNCH_CAP = 20
LAUNCH_PMIN, LAUNCH_PMAX = 1.20, 10.0  # ⚡ من 1.20 لين 10$ (طلب المستخدم 30/12)   # سعر البداية (قبل الطلعة) — الطلعة نفسها توصل لأي سعر
def check_launch(yf, state, sym, d1, now):
    nny = now.astimezone(NY); m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (240 <= m < 1200):
        return 0                                    # ⚡ من البري ماركت لين نهاية الأفتر
    st = state["hunter"].setdefault("launch", {}); day = str(nny.date())
    if st.get(sym) == day:
        return 0
    cnt = st.get("_cnt") if (st.get("_cnt") or {}).get("day") == day else {"day": day, "n": 0}
    if cnt["n"] >= LAUNCH_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 15:
        return 0
    last_t = d1.index[-1].to_pydatetime()
    if now - last_t > timedelta(minutes=8):
        return 0
    i0 = -2 if now - last_t < timedelta(seconds=60) else -1      # آخر شمعة مقفلة
    found = False
    for i in range(i0, i0 - 6, -1):                # نشوف آخر 6 شموع مقفلة (المسح الواسع ممكن يتأخر — RGP 24/12)
        if len(d1) + i < 12 or now - d1.index[i].to_pydatetime() > timedelta(minutes=8):
            break
        bar = d1.iloc[i]; prior = d1.iloc[i - 10:i]
        o, h, l, c = (float(bar[x]) for x in ("Open", "High", "Low", "Close"))
        if o <= 0 or len(prior) < 8:
            continue
        pcl = float(prior["Close"].iloc[-1])
        if not (LAUNCH_PMIN <= pcl <= LAUNCH_PMAX):     # ⚡ سعر البداية من 1.05 لين 3.50 — وين ما وصلت الطلعة (طلب المستخدم 24/12)
            continue
        body = max(c / o - 1, c / pcl - 1 if pcl > 0 else 0) * 100   # الجسم أو القفزة من إغلاق الشمعة اللي قبلها (فجوة) — مثل صورة المستخدم
        long_wick = (h - c) > 0.25 * max(h - min(l, pcl), 1e-9)   # ذيل طويل فوق: نرسل بتحذير (طلب المستخدم 23/12)
        acc_hi = float(prior["High"].max())            # سقف التجميع (الدقايق الهادية قبلها)
        if body < LAUNCH_MIN:                           # ⚡ أقل من LAUNCH_MIN ما يرسل
            continue
        if c <= o or c < acc_hi * 1.03:                 # ⚡ تقفل مرتفعة بوضوح فوق التجميع (+3%) — طلب المستخدم 23/12
            continue                                    # لازم 5%+ وتقفل قرب قمتها
        # سهم ميت = شموع منقطة (خط بدون حركة) أو دقايق ناقصة بدون تداول — نتجاهله (طلب المستخدم: ERNA)
        flat = int(((prior["High"] - prior["Low"]) <= prior["Close"] * 0.001).sum())
        span = (bar.name - prior.index[0]).total_seconds() / 60
        ext = not (570 <= m < 960)                     # برا السوق: التداول متقطع طبيعي (CMRC 24/12)
        if flat >= 8 or span > (240 if ext else 20):   # شموع صغيرة هادية = تجميع (مقبول) | دقايق ناقصة أو كلها خطوط = سهم ميت
            continue
        pr = ((prior["High"] - prior["Low"]) / prior["Close"]).mean() * 100
        if pr > 1.5 or float(prior["High"].max()) > o * 1.03:
            continue                                    # قبلها هدوء (مو وسط فوضى)
        p30 = d1.iloc[max(0, len(d1) + i - 30):len(d1) + i]   # مسار عرضي مستقيم، مو جاي من نزول (طلب المستخدم 24/12)
        if len(p30) >= 10:
            c0, c1 = float(p30["Close"].iloc[0]), float(p30["Close"].iloc[-1])
            rng30 = float(p30["High"].max()) / max(float(p30["Low"].min()), 1e-9) - 1
            if c1 < c0 * 0.97 or rng30 > 0.08:
                continue
        found = True
        break
    if not found:
        return 0
    # لازم ينطلق من دعم أو من منطقة تجميع (طلب المستخدم)
    # 📦 تجميع = آخر 5 أيام تداول (أسبوع) أو أكثر في نطاق ≤35%، والانطلاقة تبدأ من داخله (طلب المستخدم)
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    # أي منطقة تجميع أسبوع أو أكثر (أسبوعين، شهر، سنة) — حديثة أو قديمة (طلب المستخدم)
    box = False; box_lo = box_hi = 0.0; box_days = 0; box_txt = ""
    if dd is not None and len(dd) >= 5:
        lo_, hi_ = float("inf"), 0.0; n_ = 0
        for _, r in dd.iloc[::-1].iterrows():            # 1) تجميع حديث: من أمس ورا ما دام النطاق ≤20%
            lo2, hi2 = min(lo_, float(r["Low"])), max(hi_, float(r["High"]))
            if lo2 <= 0 or (hi2 / lo2 - 1) * 100 > 35.0:
                break
            lo_, hi_, n_ = lo2, hi2, n_ + 1
        if n_ >= 5 and lo_ * 0.97 <= o <= hi_ * 1.03:
            box, box_lo, box_hi, box_days = True, lo_, hi_, n_
            box_txt = f"📦 بعد تجميع {n_} يوم ({fp(box_lo)}–{fp(box_hi)})"
        else:                                             # 2) منطقة تجميع قديمة: سكّر عندها 10+ أيام خلال سنة
            near = dd[(dd["Close"] >= o * 0.92) & (dd["Close"] <= o * 1.08)]
            if len(near) >= 10:
                box, box_lo, box_hi, box_days = True, float(near["Close"].min()), float(near["Close"].max()), len(near)
                box_txt = f"📦 منطقة تجميع قديمة ({len(near)} يوم خلال سنة) ({fp(box_lo)}–{fp(box_hi)})"
    et = d1.index.tz_convert(NY); mm = et.hour * 60 + et.minute
    tdy = d1[(et.date == nny.date())].iloc[:-1 if i == -2 else None]
    refs = []
    if len(tdy) > 20:
        refs.append((float(tdy["Low"].iloc[:-1].min()), "قاع اليوم"))
    regc = d1[(et.date <= nny.date()) & (mm >= 570) & (mm < 960) & (d1.index < bar.name)]
    if len(regc):
        refs.append((float(regc["Close"].iloc[-1]), "إغلاق السوق"))
    base_lo = float(d1.iloc[max(0, len(d1) + i - 20):len(d1) + i]["Low"].min())
    sup = next(((v, n) for v, n in refs if v > 0 and v * 0.95 <= base_lo <= v * 1.05), None)
    if sup:                                         # الدعم يصلح بس إذا السهم مو في ترند هابط (VERI)
        hi_ref = max(float(dd["High"].iloc[-1]) if dd is not None and len(dd) else 0.0,
                     float(tdy["High"].max()) if len(tdy) else 0.0)
        if hi_ref > 0 and c < hi_ref * 0.85:
            sup = None
    if not box_txt:                                 # ما فيه تجميع أيام: نكتب تجميع الدقايق
        box_txt = f"📦 طلعت من تجميع ({fp(float(prior['Low'].min()))}–{fp(acc_hi)})"
    base_txt = (f"🧱 انطلق من دعم {fp(sup[0])} ({sup[1]})" if sup else "") + \
               ((" | " if sup else "") + box_txt)
    with _lock:
        st[sym] = day; cnt["n"] += 1; st["_cnt"] = cnt
        state["watch"][sym] = time.time()
    o = min(o, pcl) if pcl > 0 else o           # بداية الحركة = أقل من الافتتاح أو إغلاق اللي قبلها (فجوة)
    hgt = c - o
    ent = (o + c) / 2                               # الدخول على نص جسم الشمعة (ترجيع) بدل ملاحقة القمة
    stop = max(o * 0.995, ent * (1 - MAX_STOP / 100))
    tg = (c, c + hgt, c + 2 * hgt)
    title, body_txt = compact(sym, f"⚡ انطلاق +{body:.0f}% في دقيقة", ent, None, stop, tg,
                              base_txt + (f"\n⚠️ ذيل طويل فوق ({fp(h)}) — انتبه، الأقوى لو الشمعة الجاية تقفل فوقه" if long_wick else "") + "\n📍 أمر محدد على نص الشمعة — لا تلحقه\n⏱️ غالباً يرجع بعد 3–15 دقيقة — بيع بسرعة عند 🎯1", kind="⚡ بداية حركة")
    send(title, body_txt, click=chart(sym), priority=5, tags=[])
    return 1
F2_MODE = True         # 👀 شمعة دقيقتين واضحة تطلع من أي تجميع بعد الإغلاق — للمراقبة فقط (طلب المستخدم 1/1/2027)
F2_MIN, F2_BODY, F2_CAP = 3.0, 0.60, 30   # +3%، الجسم 60%+ من الشمعة، 30 بالليلة بالكثير
F2_BOX, F2_WID = 5, 5.0                   # التجميع = 5 شموع دقيقتين أو أكثر في نطاق 5% أو أقل
F2_PMIN, F2_PMAX = 1.20, 10.0
def first2m(x, j):
    """شمعة دقيقتين واضحة تقفل فوق أي تجميع قبلها (x = شموع مقفلة: وقت، افتتاح، أعلى، أدنى، إغلاق)"""
    if j < F2_BOX:
        return None
    t, o, h, l, c = x[j][:5]; b = x[j-F2_BOX:j]; pc = b[-1][4]
    if (t - b[0][0]).total_seconds() > F2_BOX * 360:
        return None                                   # تداول متقطع — ما فيه تجميع
    hi, lo = max(z[2] for z in b), min(z[3] for z in b)
    if lo <= 0 or (hi / lo - 1) * 100 > F2_WID or c <= o or c <= hi:
        return None                                   # لازم تجميع، وتقفل فوق سقفه
    st = min(o, pc); up = (c / st - 1) * 100
    if up < F2_MIN or (c - st) < F2_BODY * (max(h, c) - min(l, st)):
        return None                                   # شمعة واضحة: قوية وجسمها ممتلي
    n = F2_BOX                                        # كم طول التجميع فعلياً (للعرض)
    while n < j and (max(hi, x[j-n-1][2]) / min(lo, x[j-n-1][3]) - 1) * 100 <= F2_WID:
        n += 1; hi = max(hi, x[j-n][2]); lo = min(lo, x[j-n][3])
    return up, hi, lo, (t - x[j-n][0]).total_seconds() / 60
def check_first2m(yf, state, sym, d1, now):
    nny = now.astimezone(NY); day = str(nny.date())
    if session(now) != "بعد الإغلاق":
        return 0
    st = state["hunter"].setdefault("f2", {})
    if st.get(sym) == day:
        return 0                                      # مرة وحدة لكل سهم بالليلة
    cnt = st.get("_cnt") if (st.get("_cnt") or {}).get("day") == day else {"day": day, "n": 0}
    if cnt["n"] >= F2_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 15 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=10):
        return 0
    et = d1.index.tz_convert(NY); mm = et.hour * 60 + et.minute
    reg = (mm >= 570) & (mm < 960)
    td = d1[(et.date == nny.date()) & reg]
    if not len(td) or not (F2_PMIN <= float(td["Close"].iloc[-1]) <= F2_PMAX):
        return 0
    g = {}
    for t, r in d1[(et.date == nny.date()) & (mm >= 930)].iterrows():
        k = t.to_pydatetime(); k = k.replace(minute=k.minute - k.minute % 2, second=0, microsecond=0)
        o, h, l, c = (float(r[v]) for v in ("Open", "High", "Low", "Close"))
        g[k] = (k, g[k][1], max(g[k][2], h), min(g[k][3], l), c) if k in g else (k, o, h, l, c)
    x = [g[k] for k in sorted(g) if now >= k + timedelta(seconds=125)]    # الشموع المقفلة بس
    for j in range(len(x) - 1, F2_BOX - 1, -1):
        t = x[j][0]; age = (now - t).total_seconds() / 60 - 2
        if age > 8 or t.astimezone(NY).hour < 16:
            break
        s = first2m(x, j)
        if not s:
            continue
        up, bhi, blo, bmin = s; c = x[j][4]; p = float(d1["Close"].iloc[-1])
        with _lock:
            if st.get(sym) == day:
                return 0
            st[sym] = day; cnt["n"] += 1; st["_cnt"] = cnt
        find_exchange(yf, sym)
        send(f"👀 طلعت من تجميع | {sym} | +{up:.0f}% | {fp(c)}", "\n".join([
            f"🕯️ شمعة دقيقتين مرتفعة قفلت {fp(c)} (+{up:.1f}%)",
            f"📦 طلعت من تجميع {bmin:.0f} دقيقة ({fp(blo)}–{fp(bhi)})",
            f"💵 السعر الحين {fp(p)}" + (f" — ⚠️ الشمعة قفلت قبل {age:.0f} دقايق" if age >= 3 else ""),
            "⛔ للمراقبة فقط — مو تنبيه دخول (بالتجربة: 1 من 4 وصل +5%، والمتوسط خسارة)",
            f"🕒 {datetime.now(RIYADH).strftime('%H:%M')}"]), click=chart(sym), priority=4, tags=[])
        return 1
    return 0
BRK_MODE = False      # 🚀 (موقوف بطلب المستخدم — يتكرر مع 🔻) إعادة اختبار الاختراق (تجربة — طلب المستخدم): كسر قمة 5 أيام → أمر عند المقاومة المكسورة
BRK_CAP = 20
def check_break(yf, state, sym, d1, now):
    nny = now.astimezone(NY); m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (240 <= m < 1200) or neg_today(state, sym):
        return 0
    st = state["hunter"].setdefault("brk", {}); day = str(nny.date())
    if st.get(sym) == day:
        return 0
    cnt = st.get("_cnt") if (st.get("_cnt") or {}).get("day") == day else {"day": day, "n": 0}
    if cnt["n"] >= BRK_CAP:
        return 0
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 30 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=5):
        return 0
    long_base_days(yf, sym, 1.0)
    dd = _cache.get(f"daily_{sym}_{nny.date()}")
    if dd is None or len(dd) < 5:
        return 0
    wk = dd.iloc[-5:]
    R = float(wk["High"].max()); lo5 = float(wk["Low"].min())
    if R <= 0 or R > MAX_PRICE or lo5 <= 0:
        return 0
    et = d1.index.tz_convert(NY)
    tdy = d1[et.date == nny.date()]
    if len(tdy) < 10:
        return 0
    _, b3 = to_bars(tdy)
    if len(b3) < 3:
        return 0
    done = b3.iloc[:-1] if now - b3.index[-1].to_pydatetime() < timedelta(minutes=BAR_MIN) else b3
    if len(done) < 2:
        return 0
    last = done.iloc[-1]; c = float(last["Close"])
    if c < R * 1.01:
        return 0
    # 🚀 الاختراق الثاني بس (ملاحظة المستخدم): كسر أول → فشل وسكّر تحت المقاومة → كسر ثاني الحين
    cl = done["Close"].values[:-1]
    up = [k for k, v in enumerate(cl) if v >= R * 1.01]
    if not up:
        return 0                                    # هذا الاختراق الأول — نسجّله بس وما نرسل
    i1 = up[0]
    dn = [k for k in range(i1 + 1, len(cl)) if cl[k] < R]
    if not dn:
        return 0                                    # ما فشل بعد الأول (ما زال فوق) — مو اختراق ثاني
    i2 = dn[0]
    if any(cl[k] >= R * 1.01 for k in range(i2 + 1, len(cl))):
        return 0                                    # الكسر الثاني صار قبل — فاتنا
    pb_lo = float(done["Low"].iloc[i1:].min())      # قاع الرجعة بين الاختراقين
    t_first = done.index[i1].tz_convert(RIYADH).strftime("%H:%M")
    prior = tdy.iloc[-11:-1]                         # سهم حي (مو شموع منقطة)
    if int(((prior["High"] - prior["Low"]) <= prior["Close"] * 0.001).sum()) >= 4:
        return 0
    if 570 <= m < 960:                               # وقت السوق: حجم 3 أضعاف المعتاد
        vv = done["Volume"].iloc[-21:-1]
        if len(vv) >= 5 and vv.mean() > 0 and float(last["Volume"]) < 3 * vv.mean():
            return 0
    entry = R * 1.01
    stop = max(min(pb_lo * 0.995, R * 0.99), entry * (1 - MAX_STOP / 100))   # تحت قاع الرجعة
    h = R - lo5
    t1 = max(R + h * 0.5, entry * 1.05); t2 = max(R + h, t1 * 1.04); t3 = max(R + h * 1.618, t2 * 1.04)
    with _lock:
        st[sym] = day; cnt["n"] += 1; st["_cnt"] = cnt
        state["watch"][sym] = time.time()
    title, body = compact(sym, f"🚀 كسر قمة 5 أيام {fp(R)} مرتين — الأول فشل {t_first} (السعر {fp(c)})", entry, None, stop, (t1, t2, t3),
                          f"📉 قاع الرجعة بينهم {fp(pb_lo)}\n📍 لا تلحقه — أمر محدد عند المقاومة المكسورة", kind="🚀 اختراق ثاني")
    send(title, body, click=chart(sym), priority=4, tags=[])
    return 1
def low_5d_daily(yf, sym):
    long_base_days(yf, sym, 1.0)
    d = _cache.get(f"daily_{sym}_{datetime.now(NY).date()}")
    if d is None or d.empty:
        return 0.0
    return float(d["Low"].iloc[-5:].min())
def check_liq(yf, state, sym, d1, now):
    """💧 دخول: سيولة كبيرة تدخل عند القاع/الدعم | خروج: لما تضعف السيولة"""
    nny = now.astimezone(NY)
    if nny.weekday() >= 5 or not (9 * 60 + 30 <= nny.hour * 60 + nny.minute < 16 * 60):
        return 0                                   # يعتمد على الحجم: الجلسة الرسمية بس
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 60 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    _, d = to_bars(d1)
    if len(d) < 30:
        return 0
    lq = state["hunter"].setdefault("liq", {})
    if lq.get("_ver") != 2:                        # نسخة الشروط الجديدة: نمسح الصفقات القديمة عشان ما يجيك خروج عليها
        with _lock:
            lq.clear(); lq["_ver"] = 2
    pos = lq.get(sym)
    tail = [f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}"]
    elapsed = (now - d.index[-1].to_pydatetime()).total_seconds()
    live = elapsed < BAR_MIN * 60
    closed = d.iloc[:-1] if live else d
    # ===== 🔴 متابعة الصفقة: الخروج لما تضعف السيولة =====
    if pos and pos.get("open") and time.time() - pos.get("t", 0) > 8 * 3600:
        with _lock:
            pos["open"] = False                            # نهاية اليوم: نوقف المتابعة بدون رسالة
    if pos and pos.get("open"):
        after = closed[closed.index > pd.Timestamp(pos["bar"], unit="s", tz="UTC")]
        p = float(d["Close"].iloc[-1])
        pos["peak"] = max(pos.get("peak", pos["e"]), float(d["High"].iloc[-1]))
        if pos["peak"] >= pos["e"] * (1 + LQ_BE_UP / 100) and pos["stop"] < pos["e"]:
            pos["stop"], pos["be"] = pos["e"], True       # 🛡️ صار رابح 3% ← الوقف على سعر الدخول
        why = None
        if len(after):
            lc = after.iloc[-1]
            if LQ_ONLY_PROFIT_EXIT:
                pass                                       # خروج واحد بس: ضعفت السيولة وأنت رابح
            elif float(lc["Close"]) < pos["stop"]:
                why, ttl = ((f"🛡️ كان رابح 3%+ ورجع تحت سعر الدخول {fp(pos['stop'])} — اطلع قبل ما تكبر الخسارة", "🛡️ خروج — رجع لسعر الدخول")
                            if pos.get("be") else
                            (f"🛑 سكّر تحت قاع شمعة الدخول {fp(pos['stop'])}", "🛑 خروج — ضرب الوقف"))
            elif float(lc["Close"]) < float(lc["Open"]) and float(lc["Volume"]) > pos["v"]:
                why, ttl = "🔻 شمعة حمراء حجمها أكبر من سيولة الدخول — البايع صار أقوى", "🔻 خروج — بيع قوي"
            if why is None and len(after) >= LQ_DRY_BARS:
                last = after.iloc[-LQ_DRY_BARS:]
                dry = bool((last["Volume"] < pos["v"] * LQ_DRY).all())
                no_hi = float(last["High"].max()) <= float(after["High"].iloc[:-LQ_DRY_BARS].max() if len(after) > LQ_DRY_BARS else pos["e_hi"])
                if dry and no_hi and p >= pos["e"] * 1.01:   # نشفت السيولة وأنت رابح 1%+ بس
                    ttl = "🔴 خروج — ضعفت السيولة وأنت رابح"
                    why = f"💧 السيولة نشفت — {LQ_DRY_BARS} شموع حجمها أقل من {LQ_DRY * 100:.0f}% من سيولة الدخول وما فيه قمة جديدة"
        if why and pos.get("seen_bar") != int(closed.index[-1].timestamp()):
            with _lock:
                pos["open"] = False
                pos["seen_bar"] = int(closed.index[-1].timestamp())
            g = (p / pos["e"] - 1) * 100
            send(ttl.replace("خروج —", f"خروج {sym} —") + f" | {fp(p)} ({g:+.1f}%)", "\n".join([
                why,
                f"↩️ هذا خروج لتنبيه 💧 دخول {sym} الساعة {datetime.fromtimestamp(pos['t'], RIYADH).strftime('%H:%M')}",
                f"💰 الدخول {fp(pos['e'])} ← الحين {fp(p)} ({g:+.1f}%) | القمة {fp(pos['peak'])} ({(pos['peak'] / pos['e'] - 1) * 100:+.1f}%)",
            ] + tail), click=chart(sym), priority=5, tags=["red_circle"])
            return 1
        return 0
    # ===== 🟢 الدخول: سيولة تدخل عند القاع/الدعم =====
    if _cache.get("avgvol", {}).get(sym, LQ_MIN_AVG_VOL) < LQ_MIN_AVG_VOL:
        return 0                                   # سهم ضعيف التداول: خروجه صعب
    if pos and time.time() - pos.get("t", 0) < LQ_COOLDOWN_MIN * 60:
        return 0
    if not live or elapsed < MIN_BAR_SEC:
        return 0
    lv = d.iloc[-1]
    o, h, l, c, v = (float(lv[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
    if not (LQ_MIN_PRICE <= c < MAX_PRICE) or c <= o or v <= 0 or (c / o - 1) * 100 < LQ_MIN_UP:
        return 0
    sh = _cache.get("shares", {}).get(sym)
    if sh and sh > LQ_MAX_SHARES:
        return 0
    rg = max(h - l, 1e-9)
    if (c - l) / rg < 0.5:
        return 0
    vol = closed["Volume"]
    ref = float(vol[vol > 0].iloc[-20:].mean()) if (vol > 0).any() else 0
    pv = v * BAR_MIN * 60 / elapsed
    if ref <= 0 or pv < ref * LQ_VOL_X or pv * c < LQ_MIN_DOLLARS:
        return 0
    et = d1.index.tz_convert(NY)
    tday = d1[et.date == nny.date()]
    day_lo = float(tday["Low"].min()) if len(tday) else l
    sup_day = day_lo
    near_day = min(l, o) <= sup_day * (1 + LQ_NEAR_SUP / 100)
    lo5 = low_5d_daily(yf, sym)
    near_5d = lo5 > 0 and min(l, o) <= lo5 * (1 + LQ_NEAR_SUP / 100)
    if not (near_day or near_5d):
        return 0
    # لازم يكون "قاع" مو سهم طالع: السعر تحت منتصف مدى اليوم
    day_hi = float(tday["High"].max()) if len(tday) else h
    if len(tday) and o > (day_hi + day_lo) / 2:
        return 0
    sup = min(x for x in (sup_day, lo5) if x > 0) if near_5d else sup_day
    stop = l * 0.995
    hour = [t for t in lq.setdefault("_hour", []) if time.time() - t < 3600]
    if len(hour) >= LQ_MAX_PER_HOUR:
        return 0
    lq["_hour"] = hour + [time.time()]
    with _lock:
        lq[sym] = {"open": True, "t": time.time(), "e": c, "e_hi": h, "stop": stop, "v": pv,
                   "bar": int(d.index[-1].timestamp()), "peak": c}
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    risk = max(c - stop, c * 0.005)
    send(f"💧 دخول {sym} — سيولة من الدعم | {fp(c)}", "\n".join([
        f"🧲 سيولة دخلت عند {'قاع آخر 5 أيام' if near_5d else 'قاع اليوم'} {fp(sup)}",
        f"📊 حجم الشمعة {pv / ref:.1f}× المعتاد — ~{pv * c / 1e3:.0f} ألف $",
        f"💰 الدخول: {fp(c)} (الشمعة لها {int(elapsed)} ثانية)",
        f"🛑 الوقف: {fp(stop)} ({(stop / c - 1) * 100:.1f}%) تحت شمعة الدخول",
        f"🎯 هدف 1: {fp(c + risk)} | هدف 2: {fp(c + 2 * risk)}",
        "🔴 يجيك خروج لما تضعف السيولة وأنت رابح — حط الوقف بنفسك في الوسيط",
        "", news_line(news),
    ] + tail), click=chart(sym), priority=5, tags=["droplet"])
    return 1
def alpaca_bars(symbols, start, end, feed, tf="1Min"):
    """شموع دقيقة لعدة أسهم من Alpaca (مع الصفحات)"""
    out = {}
    fmt = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    token = None
    for _ in range(60):
        q = {"symbols": ",".join(symbols), "timeframe": tf, "start": fmt(start), "end": fmt(end),
             "feed": feed, "limit": 10000}
        if token:
            q["page_token"] = token
        req = urllib.request.Request("https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(q),
                                     headers={"APCA-API-KEY-ID": ALPACA_KEY, "APCA-API-SECRET-KEY": ALPACA_SECRET})
        js = None
        for k in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    js = json.loads(r.read().decode())
                break
            except Exception as e:
                time.sleep(2 * (k + 1))
        if js is None:
            break
        for sym, bars in (js.get("bars") or {}).items():
            out.setdefault(sym, []).extend(bars)
        token = js.get("next_page_token")
        if not token:
            break
    return out
def ext_movers(syms, start, end, feed, ref_close, min_dollars):
    rows = []
    for k in range(0, len(syms), 100):
        bars = alpaca_bars(syms[k:k + 100], start, end, feed)
        for sym, bs in bars.items():
            pc = ref_close.get(sym)
            if not pc or not bs:
                continue
            last = float(bs[-1]["c"]); hi = max(float(b["h"]) for b in bs)
            dol = sum(float(b["v"]) * float(b.get("vw") or b["c"]) for b in bs)
            ntr = sum(int(b.get("n") or 0) for b in bs)
            chg, hchg = (last / pc - 1) * 100, (hi / pc - 1) * 100
            if chg >= EX_MIN_UP and dol >= min_dollars and last < MAX_PRICE:
                rows.append({"sym": sym, "pc": pc, "last": last, "chg": chg, "hchg": hchg, "dol": dol, "n": ntr})
        time.sleep(0.4)
    rows.sort(key=lambda r: r["chg"], reverse=True)
    return rows
def regular_closes(syms, day):
    """إغلاق الجلسة الرسمية (آخر شمعة قبل 4:00 العصر نيويورك) من SIP"""
    s_ = datetime(day.year, day.month, day.day, 15, 50, tzinfo=NY)
    e_ = datetime(day.year, day.month, day.day, 16, 0, tzinfo=NY)
    ref = {}
    for k in range(0, len(syms), 100):
        for sym, bs in alpaca_bars(syms[k:k + 100], s_, e_, "sip").items():
            if bs:
                ref[sym] = float(bs[-1]["c"])
        time.sleep(0.4)
    return ref
def send_ext_list(kind, rows, state):
    cands = set(((state["hunter"].get("cand") or {}).get("list") or {}).keys())
    name = {"ah": "🌆 تحركات الأفتر ماركت أمس", "pm": "📈 الأكثر ارتفاعاً قبل الافتتاح"}.get(kind, "🌃 تحركات التداول الليلي")
    if not rows:
        send(f"{name} — ما فيه شي قوي", f"ما فيه سهم تحت {MAX_PRICE:.0f}$ طلع {EX_MIN_UP:.0f}%+ بسيولة كافية", priority=2, tags=["zzz"])
        return
    items = rows[:EX_LIST_N]
    parts = [items[k:k + 3] for k in range(0, len(items), 3)]
    for pi, part in enumerate(parts, 1):
        lines, acts = [], []
        for n, r in enumerate(part, (pi - 1) * 3 + 1):
            star = " ⭐ من المرشحين" if r["sym"] in cands else ""
            lines.append(f"{n}. {r['sym']} {r['chg']:+.0f}% — {fp(r['last'])} (إغلاق {fp(r['pc'])}){star}\n"
                         f"   🔝 أعلى {r['hchg']:+.0f}% | 💵 {r['dol'] / 1e3:.0f} ألف $ | {r['n']} صفقة")
            acts.append((f"📈 {r['sym']}", chart(r["sym"])))
        if pi == len(parts):
            lines += ["", "⏱️ بيانات Alpaca متأخرة 15 دقيقة", "👀 هذي أسهم تحركت قبل الافتتاح — راقبها في البريماركت"]
        send(f"{name} ({pi}/{len(parts)})", "\n".join(lines), click=acts[0][1], priority=3,
             tags=[{"ah": "city_sunset", "pm": "chart_with_upwards_trend"}.get(kind, "night_with_stars")], actions=acts)
TOP3_AT = (9, 0)      # 🏆 أفضل 3 أسهم اليوم: 9:00 الصبح نيويورك (5 العصر الرياض) قبل الافتتاح
TOP3_MIN_UP = 8.0     # طالع 8%+ في البريماركت
TOP3_MIN_DOL = 100_000
def pick_top3(yf, state, syms, today):
    """🏆 من الأسهم اللي طلعت في الأفتر/البريماركت وفيها زخم: نرتبها ونختار 3"""
    prev = today - timedelta(days=3 if today.weekday() == 0 else 1)
    ref = regular_closes(syms, prev)
    end = min(datetime.now(timezone.utc) - timedelta(minutes=16),
              datetime(today.year, today.month, today.day, 9, 30, tzinfo=NY))
    pm = {r["sym"]: r for r in ext_movers_any(syms, datetime(today.year, today.month, today.day, 4, 0, tzinfo=NY),
                                               end, "sip", ref, TOP3_MIN_UP, TOP3_MIN_DOL)}
    ah = {r["sym"]: r for r in ext_movers_any(list(pm), datetime(prev.year, prev.month, prev.day, 16, 0, tzinfo=NY),
                                               datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY), "sip", ref, 5.0, 10_000)}
    cands = (state["hunter"].get("cand") or {}).get("list") or {}
    rows = []
    for sym, r in pm.items():
        if not (MIN_PRICE <= r["pc"] <= MAX_PRICE):
            continue
        fl = float((cands.get(sym) or {}).get("float") or _cache.get("shares", {}).get(sym) or 0)
        hold = r["last"] >= r["hi"] * 0.8
        why, sc = [], 0.0
        sc += min(r["chg"], 100) / 20; why.append(f"🌅 بريماركت {r['chg']:+.0f}%")
        if hold:
            sc += 1.5; why.append("💪 ماسك قرب القمة")
        else:
            sc -= 1.5; why.append(f"⚠️ رجع من القمة {fp(r['hi'])}")
        if r["dol"] >= 2e6:
            sc += 2; why.append(f"💵 سيولة {r['dol'] / 1e6:.1f}M$")
        elif r["dol"] >= 500e3:
            sc += 1; why.append(f"💵 سيولة {r['dol'] / 1e3:.0f}K$")
        if sym in ah:
            sc += 1.5; why.append(f"🌆 بدأ من الأفتر أمس {ah[sym]['chg']:+.0f}%")
        if sym in cands:
            sc += 2; why.append(f"⭐ من المرشحين")
        if fl and fl < 5e6:
            sc += 2; why.append(f"🔢 فلوت صغير {fl / 1e6:.1f}M")
        elif fl and fl < 20e6:
            sc += 1; why.append(f"🔢 فلوت {fl / 1e6:.1f}M")
        rows.append((sc, sym, r, why))
    rows.sort(key=lambda x: x[0], reverse=True)
    return rows[:3], len(pm)
def send_watch(rows, pd_):
    """👀 أسهم طارت في الأفتر — للمراقبة: طرف الذيل المتوقع + الدخول + الوقف + الأهداف"""
    rows = [x for x in rows if x["chg"] <= 300 and not (len(x["sym"]) == 5 and x["sym"].endswith("W"))]  # نتجاهل الدمج العكسي والوارنت
    rows = sorted(rows, key=lambda x: -x["dol"])[:WATCH_N]
    rows = sorted(rows, key=lambda x: -x["chg"])
    if not rows:
        send("👀 أسهم للمراقبة — ما فيه شي طار في الأفتر", f"ما فيه سهم تحت {fp(MAX_PRICE)} طلع {WATCH_MIN_UP:.0f}%+ قبل الإغلاق أو في الأفتر أو الليل ({pd_}) بسيولة كافية", priority=3, tags=["eyes"])
        return
    L = [f"تحركت قبل إغلاق {pd_} وفي الأفتر والليل — راقبها في البريماركت", ""]
    for i, x in enumerate(rows, 1):
        pc, hi, last = x["pc"], x["hi"], x["last"]
        rng = hi - pc
        z38, z50, z618 = hi - .382 * rng, hi - .5 * rng, hi - .618 * rng
        stop = max(z618 * .995, z38 * (1 - MAX_STOP / 100))
        t1, t2, t3 = hi - .236 * rng, hi, hi + .272 * rng
        pc_ = lambda v: f"{(v / z38 - 1) * 100:+.0f}%"
        where = "فوق المنطقة — انتظر" if last > z38 * 1.02 else ("📍 داخل المنطقة" if last >= z50 * .99 else "⚠️ نزل تحت المنطقة")
        L += [f"{i}. {x.get('src', '')} {x['sym']} +{x['chg']:.0f}% — آخر سعر {fp(last)} (إغلاق {fp(pc)} | أعلى {fp(hi)}) | سيولة {x['dol'] / 1e3:,.0f} ألف$",
              f"   📍 طرف الذيل: {fp(z50)} – {fp(z38)} | {where}",
              f"   🛒 الدخول: {fp(z38)}  🛑 الوقف: {fp(stop)} ({pc_(stop)})",
              f"   🎯 {fp(t1)} ({pc_(t1)}) | {fp(t2)} ({pc_(t2)}) | {fp(t3)} ({pc_(t3)})", ""]
    L += ["💡 لا تطارد — حط أمرك المحدد عند الدخول وانتظر الذيل", "⚠️ طلعات الأفتر كثير ترجع — التزم بالوقف",
          f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض"]
    send(f"👀 أسهم للمراقبة اليوم ({len(rows)}) — طارت في الأفتر", "\n".join(L), click=chart(rows[0]["sym"]), priority=4, tags=["eyes"])
def closes_at(syms, day, hh, mm):
    """سعر السهم عند وقت معيّن (آخر شمعة قبله بـ10 دقايق) — مرجع لحركة آخر ساعة قبل الإغلاق"""
    e_ = datetime(day.year, day.month, day.day, hh, mm, tzinfo=NY)
    ref = {}
    for k in range(0, len(syms), 100):
        for sym, bs in alpaca_bars(syms[k:k + 100], e_ - timedelta(minutes=10), e_, "sip").items():
            if bs:
                ref[sym] = float(bs[-1]["c"])
        time.sleep(0.4)
    return ref
def ext_movers_any(syms, start, end, feed, ref_close, min_up, min_dollars):
    rows = []
    for k in range(0, len(syms), 100):
        for sym, bs in alpaca_bars(syms[k:k + 100], start, end, feed).items():
            pc = ref_close.get(sym)
            if not pc or not bs:
                continue
            last = float(bs[-1]["c"]); hi = max(float(b["h"]) for b in bs)
            dol = sum(float(b["v"]) * float(b.get("vw") or b["c"]) for b in bs)
            vol = sum(float(b["v"]) for b in bs)
            chg = (last / pc - 1) * 100
            if chg >= min_up and dol >= min_dollars:
                rows.append({"sym": sym, "pc": pc, "last": last, "hi": hi, "chg": chg, "dol": dol,
                             "vwap": dol / vol if vol else last, "lo": min(float(b["l"]) for b in bs)})
        time.sleep(0.4)
    return rows
def top3_levels(r):
    """منطقة الدخول = حول VWAP البريماركت (فوق إغلاق أمس) | الوقف تحتها | 3 أهداف من قمة البريماركت"""
    z_lo = max(r["vwap"] * 0.98, r["pc"] * 1.02)
    z_lo = min(z_lo, r["last"] * 0.99)
    z_hi = min(z_lo * 1.04, max(r["last"], z_lo * 1.01))
    stop = max(r["pc"] * 0.98, z_lo * 0.92)
    rng = max(r["hi"] - z_lo, z_lo * 0.08)
    t1 = max(r["hi"], z_hi * 1.08)
    return z_lo, z_hi, stop, t1, t1 + rng * 0.5, t1 + rng
def send_top3(yf, rows, n_pm):
    if not rows:
        send("🏆 أفضل 3 اليوم — ما فيه شي قوي", f"ما فيه سهم ({fp(MIN_PRICE)}-{fp(MAX_PRICE)}) طالع {TOP3_MIN_UP:.0f}%+ في البريماركت بسيولة كافية",
             priority=3, tags=["zzz"])
        return
    lines, acts = [], []
    for n, (sc, sym, r, why) in enumerate(rows, 1):
        find_exchange(yf, sym)
        news = latest_news(yf, sym)
        z_lo, z_hi, stop, t1, t2, t3 = top3_levels(r)
        pc_ = lambda x: f"{(x / z_hi - 1) * 100:+.0f}%"
        lines += [f"{n}. {sym} — {fp(r['last'])} ({r['chg']:+.0f}% عن إغلاق أمس {fp(r['pc'])})",
                  "   " + " | ".join(why),
                  f"   🟢 منطقة الدخول: {fp(z_lo)} - {fp(z_hi)}",
                  f"   🎯 الأهداف: {fp(t1)} ({pc_(t1)}) | {fp(t2)} ({pc_(t2)}) | {fp(t3)} ({pc_(t3)})",
                  f"   🛑 الوقف: كسر {fp(stop)} ({(stop / z_lo - 1) * 100:.0f}%)",
                  "   " + news_line(news).replace("\n", " "), ""]
        acts.append((f"📈 {sym}", chart(sym)))
    lines += [f"🔎 اخترتهم من {n_pm} سهم طالع في البريماركت",
              "💡 لا تطارد — انتظر رجوع للدعم أو كسر قمة البريماركت بحجم بعد الافتتاح",
              "⚠️ الأسعار من Alpaca متأخرة ~15 دقيقة",
              f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض"]
    send("🏆 أفضل 3 أسهم مرشحة للانفجار اليوم", "\n".join(lines), click=acts[0][1], priority=5,
         tags=["trophy"], actions=acts)
SUM_AT = [((16, 10), 0, 16 * 60, "📋 ملخص تنبيهات اليوم (بري + جلسة)"),
          ((20, 10), 16 * 60, 20 * 60, "📋 ملخص تنبيهات الأفتر")]
KIND_NAME = {"🔻": "نازل للطلب", "🟢": "يقرّب للطلب", "🧱": "نازل للدعم", "✅": "ذيل ارتداد", "🧲": "وصل القاع", "✋": "بدأ يوقف",
             "💧": "دخول سيولة", "🔚": "نهاية النزول", "⚡": "سهم يطلع", "🚀": "مرشح يطير"}
def _nums(pat, txt):
    return [float(v) for v in re.findall(pat, txt)]
def eval_alert(a, d):
    """يرجع (النتيجة، الربح%) — أمر محدد ينفّذ لو لمسه السعر، بعدين: هدف1 ولا الوقف أول"""
    m, t = a["msg"], a["title"]
    lv = _nums(r"[123]️⃣ ([\d.]+)", m) or _nums(r"\(Limit\):? ([\d.]+)", m)
    limit = bool(lv)
    if not lv:
        lv = _nums(r"دخول: ([\d.]+)", m) or _nums(r"\| ([\d.]+)\s*$", t)
    if not lv:
        return "؟", None
    st = _nums(r"(?:الوقف|وقف مقترح)[^\d\n]*([\d.]+)", m)
    tg = _nums(r"الأهداف: ([\d.]+)", m) or _nums(r"هدف 1: ([\d.]+)", m)
    stop = st[0] if st else lv[-1] * 0.9
    t1 = tg[0] if tg else lv[0] * 1.10
    after = d[d.index >= pd.Timestamp(a["t"], unit="s", tz="UTC")]
    if not len(after):
        return "؟", None
    filled = [] if limit else [lv[0]]
    for _, b in after.iterrows():
        if limit:
            for x in lv:
                if x not in filled and float(b["Low"]) <= x:
                    filled.append(x)
        if filled:
            e = sum(filled) / len(filled)
            if float(b["Low"]) <= stop:
                return "🛑 وقف", (stop / e - 1) * 100
            if float(b["High"]) >= t1:
                return "🎯 هدف1", (t1 / e - 1) * 100
    if not filled:
        return "⏸️ ما نفّذ", None
    e = sum(filled) / len(filled)
    return "⏳ مفتوحة", (float(after["Close"].iloc[-1]) / e - 1) * 100
SUM_MODE = False   # 📋 الملخص اليومي — ملغي (طلب المستخدم)
def daily_summary(yf, state, today, m_from, m_to, label):
    al = [a for a in state["hunter"].get("alog", {}).get(str(today), [])
          if m_from <= (lambda x: x.hour * 60 + x.minute)(datetime.fromtimestamp(a["t"], NY)) < m_to]
    if not al:
        send(label, "ما جاك أي تنبيه دخول في هالفترة", priority=2, tags=["clipboard"])
        return
    syms = sorted({a["sym"] for a in al})
    try:
        data = yf.download(syms, period="1d", interval="1m", prepost=True, group_by="ticker", progress=False,
                           threads=True, auto_adjust=False)
    except Exception as e:
        log(f"summary dl: {e}"); return
    rows, by = [], {}
    for a in al:
        try:
            d = get_frame(data, a["sym"], len(syms)).dropna(subset=["Close"])
            res, pnl = eval_alert(a, d)
        except Exception:
            res, pnl = "؟", None
        rows.append((a, res, pnl))
        g = by.setdefault(a["kind"], {"n": 0, "f": 0, "w": 0, "l": 0, "pnl": []})
        g["n"] += 1
        if pnl is not None:
            g["f"] += 1; g["pnl"].append(pnl)
            g["w"] += res.startswith("🎯"); g["l"] += res.startswith("🛑")
    head = ["النتيجة: لو دخلت مع كل تنبيه — هدف1 ولا الوقف أول", ""]
    for k, g in sorted(by.items(), key=lambda x: -x[1]["n"]):
        avg = sum(g["pnl"]) / len(g["pnl"]) if g["pnl"] else 0
        head.append(f"{k} {KIND_NAME.get(k, '')}: {g['n']} تنبيه | نفّذ {g['f']} | 🎯 {g['w']} | 🛑 {g['l']} | متوسط {avg:+.1f}%")
    allp = [p for _, _, p in rows if p is not None]
    if allp:
        head += ["", f"📊 الكل: {len(allp)} صفقة | ربح {sum(1 for p in allp if p > 0)} | متوسط {sum(allp) / len(allp):+.1f}%"]
    send(label, "\n".join(head), priority=3, tags=["clipboard"])
    lines = []
    for a, res, pnl in rows:
        tm = datetime.fromtimestamp(a["t"], RIYADH).strftime("%H:%M")
        lines.append(f"{tm} {a['kind']} {a['sym']} → {res}" + (f" ({pnl:+.1f}%)" if pnl is not None else ""))
    for k in range(0, len(lines), 30):
        send(f"{label} — التفاصيل {k // 30 + 1}", "\n".join(lines[k:k + 30]), priority=2, tags=["clipboard"])
# ===== 👁️ متابعة سهم بالاسم (طلب المستخدم): السيولة + الأهداف + متى تطلع =====
TRACK_SYMS = []          # 👁️ متابعة سهم بالاسم — فاضية (أوقفنا WFF بطلب المستخدم)
TRK_UPDATE_MIN = 15          # تحديث (فيه دخول ولا لا + السيولة) كل 15 دقيقة
def _trk_levels(lo, hi):
    rng = hi - lo
    return [hi + rng * 0.272, hi + rng * 0.618, hi + rng * 1.0]
def track_one(yf, state, sym, save):
    nny = datetime.now(NY)
    m = nny.hour * 60 + nny.minute
    if nny.weekday() >= 5 or not (4 * 60 <= m < 20 * 60):
        return
    d = yf.download(sym, period="5d", interval="1m", prepost=True, progress=False, auto_adjust=False)
    if d is None or d.empty:
        return
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d = d.dropna(subset=["Close"])
    et = d.index.tz_convert(NY)
    td = d[et.date == nny.date()]
    prev = d[(et.date < nny.date()) & ((et.hour * 60 + et.minute) >= 570) & ((et.hour * 60 + et.minute) < 960)]
    if len(td) < 3:
        return
    tet = td.index.tz_convert(NY)
    reg = td[(tet.hour * 60 + tet.minute) >= 570]
    pc = float(prev["Close"].iloc[-1]) if len(prev) else float(td["Open"].iloc[0])
    p = float(td["Close"].iloc[-1]); hi = float(td["High"].max()); lo = float(td["Low"].min())
    lo_before = float(td.loc[:td["High"].idxmax(), "Low"].min())
    v = reg if len(reg) else td
    vol = float(v["Volume"].sum()); dol = float((v["Close"] * v["Volume"]).sum())
    vwap = dol / vol if vol > 0 else p
    st = state["hunter"].setdefault("trk", {}).setdefault(sym, {})
    day = str(nny.date())
    if st.get("day") != day:
        st.clear(); st["day"] = day
    if not st.get("tg"):
        st["tg"] = _trk_levels(lo_before, hi); st["hit"] = 0
    tg = st["tg"]
    # آخر 15 دقيقة: سيولة وقاع قريب (الدعم)
    last15 = td[td.index >= td.index[-1] - pd.Timedelta(minutes=15)]
    prev15 = td[(td.index < td.index[-1] - pd.Timedelta(minutes=15)) & (td.index >= td.index[-1] - pd.Timedelta(minutes=30))]
    d15 = float((last15["Close"] * last15["Volume"]).sum()); d15p = float((prev15["Close"] * prev15["Volume"]).sum())
    sup = float(td["Low"].iloc[-6:-1].min()) if len(td) > 6 else float(td["Low"].min())   # قاع آخر 5 شموع
    exit_lvl = max(vwap * 0.98, sup * 0.99) if p >= vwap else sup * 0.99
    if d15p > 0 and d15 >= d15p * 1.3: liq = f"🟢 قوية وتزيد ({d15 / 1e3:,.0f} ألف$ آخر 15 دقيقة، {d15 / d15p:.1f}x)"
    elif d15p > 0 and d15 <= d15p * 0.6: liq = f"🔴 تضعف ({d15 / 1e3:,.0f} ألف$ آخر 15 دقيقة، {d15 / d15p:.1f}x)"
    else: liq = f"🟡 ثابتة ({d15 / 1e3:,.0f} ألف$ آخر 15 دقيقة)"
    tline = " | ".join(f"{fp(t)} ({(t / p - 1) * 100:+.0f}%)" for t in tg)
    # 🛒 هل فيه دخول الحين؟
    rng = hi - lo_before
    z_hi, z_lo = hi - rng * 0.382, hi - rng * 0.618
    hi10 = float(td["High"].iloc[-11:-1].max()) if len(td) > 11 else hi
    lc, lo1, op1 = float(td["Close"].iloc[-1]), float(td["Low"].iloc[-1]), float(td["Open"].iloc[-1])
    if p >= vwap and lc > hi10 and d15 >= d15p:
        ek = "brk"; stp = max(vwap * 0.97, sup * 0.99)
        eline = f"🛒 فيه دخول — كسر بسيولة: ادخل {fp(p)} | الوقف {fp(stp)} ({(stp / p - 1) * 100:.0f}%)"
    elif z_lo <= lo1 <= z_hi and lc > op1 and lc > lo1 * 1.01:
        ek = "bnc"; stp = z_lo * 0.96
        eline = f"🛒 فيه دخول — ارتد بذيل من منطقة الطلب ({fp(z_lo)}-{fp(z_hi)}): ادخل {fp(p)} | الوقف {fp(stp)}"
    elif z_lo * 0.98 <= p <= z_hi * 1.03:
        ek = "dem"; lim = max(z_lo, min(p * 0.99, (z_lo + z_hi) / 2)); stp = z_lo * 0.96
        eline = f"🛒 فيه دخول من منطقة الطلب ({fp(z_lo)}-{fp(z_hi)}): حط أمر محدد (Limit) {fp(lim)} | الوقف {fp(stp)}"
    elif p < z_lo * 0.98:
        ek = None
        eline = f"❌ ما فيه دخول — كسر منطقة الطلب ({fp(z_lo)}) — انتظر يرجع فوقها"
    else:
        ek = None
        eline = f"⏳ ما فيه دخول الحين — انتظر ينزل لـ {fp(z_hi)} (الطلب) أو يكسر {fp(max(vwap, hi10))} بسيولة"
    body = [
        f"💵 السعر {fp(p)} ({(p / pc - 1) * 100:+.0f}% عن إغلاق أمس {fp(pc)}) | قمة اليوم {fp(hi)}",
        f"💧 السيولة: {liq}",
        f"📊 حجم اليوم {vol / 1e6:.1f} مليون سهم = {dol / 1e6:.1f} مليون$ | VWAP {fp(vwap)} ({'فوقه ✅' if p >= vwap else 'تحته ⚠️'})",
        eline,
        f"🎯 الأهداف: {tline}",
        f"🚪 اطلع لو قفلت شمعة تحت {fp(exit_lvl)}",
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    now_t = time.time()
    sent = False
    # 🎯 هدف تحقق
    while st["hit"] < 3 and hi >= tg[st["hit"]]:
        k = st["hit"]; st["hit"] += 1
        send(f"🎯 {sym} حقق الهدف {k + 1}: {fp(tg[k])} | {fp(p)}", "\n".join(
            [("💰 بيع جزء وارفع الوقف لنقطة دخولك" if k < 2 else "🏁 آخر هدف — بيع الباقي أو ارفع الوقف تحت آخر شمعة")] + body),
            click=chart(sym), priority=5, tags=["dart"]); sent = True
        if st["hit"] == 3:
            st["tg"] = _trk_levels(lo_before, hi); st["hit"] = 0; tg = st["tg"]
    # 🚪 إشارة خروج: إغلاق دقيقتين تحت مستوى الخروج المحفوظ
    xl = st.get("xl")
    c2 = td["Close"].iloc[-2:].astype(float)
    if xl and len(c2) == 2 and (c2 < xl).all() and now_t - st.get("xt", 0) > 20 * 60:
        st["xt"] = now_t
        send(f"🚪 {sym} إشارة خروج — كسر {fp(xl)} | {fp(p)}", "\n".join(
            ["⚠️ قفل شمعتين تحت مستوى الخروج — لو أنت داخل فكر تطلع أو قلّل"] + body),
            click=chart(sym), priority=5, tags=["door"]); sent = True
    elif p <= hi * 0.85 and not st.get("dd15"):
        st["dd15"] = 1
        send(f"🔻 {sym} نزل 15% من القمة {fp(hi)} | {fp(p)}", "\n".join(["⚠️ تصحيح قوي — انتبه للوقف"] + body),
             click=chart(sym), priority=5, tags=["warning"]); sent = True
    # 🚀 كسر قمة اليوم بسيولة
    if p > st.get("hi_seen", hi) * 1.005 and d15 >= d15p and now_t - st.get("bt", 0) > 15 * 60:
        st["bt"] = now_t
        send(f"🚀 {sym} يكسر قمة اليوم بسيولة | {fp(p)}", "\n".join(body), click=chart(sym), priority=5, tags=["rocket"]); sent = True
    st["hi_seen"] = max(hi, st.get("hi_seen", 0))
    # 🛒 تنبيه دخول (مرة كل 20 دقيقة لكل نوع)
    if ek and not sent and now_t - st.get("e_" + ek, 0) > 20 * 60:
        st["e_" + ek] = now_t
        send(f"🛒 {sym} فيه دخول الحين | {fp(p)}", "\n".join(body), click=chart(sym), priority=5, tags=["shopping_cart"]); sent = True
    # 👁️ أول رسالة + تحديث كل 30 دقيقة
    if not sent and now_t - st.get("ut", 0) > TRK_UPDATE_MIN * 60:
        first = not st.get("ut")
        st["ut"] = now_t
        send(f"👁️ {sym} {'بدأت متابعته' if first else 'تحديث'} | {fp(p)}", "\n".join(body), click=chart(sym), priority=4, tags=["eyes"])
    st["xl"] = exit_lvl
    save()
def track_loop(yf, state, stop_at, save):
    while time.time() < stop_at:
        for sym in TRACK_SYMS:
            try:
                track_one(yf, state, sym, save)
            except Exception as e:
                log(f"track {sym}: {e}")
        time.sleep(60)
# ===== 🌙 الأسهم اللي ارتفعت في الأفتر والتداول الليلي (طلب المستخدم 30/12) =====
NIGHT_LIST = True
NL_FROM, NL_TO = (7, 0), (11, 30)   # بتوقيت الرياض: القائمة 7 الصبح، وبعدها الأسهم الجديدة بس
NL_EVERY_MIN = 30
NL_MIN_UP = 10.0
NL_MIN_PRICE = 1.0                  # تحت 1$ ما يتداول في عوائد خارج السوق
NL_N = 8                            # بالكثير في كل قسم
def night_movers(syms, now):
    """يرجع (أفتر، ليل): الأفتر مقابل إغلاق السوق، والليل مقابل آخر سعر في الأفتر"""
    ny = now.astimezone(NY)
    ev = ny.date() if ny.hour >= 20 else ny.date() - timedelta(days=1)      # مساء بداية الجلسة الليلية
    at = lambda d, h: datetime(d.year, d.month, d.day, h, 0, tzinfo=NY)
    c = _cache.get("nl")
    if not c or c["ev"] != ev:                     # الإغلاق والأفتر ثابتين — نجيبهم مرة وحدة
        daily = {}
        for k in range(0, len(syms), 100):
            daily.update(alpaca_bars(syms[k:k + 100], at(ev - timedelta(days=7), 0), at(ev, 20), "sip", "1Day"))
            time.sleep(0.4)
        day_of = lambda b: datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY).date()
        if not daily:
            raise RuntimeError("ما وصلت أسعار الإغلاق من Alpaca")
        pd_ = max(day_of(b) for bs in daily.values() for b in bs)            # آخر يوم تداول فعلي (يتخطى العطل)
        ref = {s_: float(bs[-1]["c"]) for s_, bs in daily.items() if bs and day_of(bs[-1]) == pd_}
        ah = {x["sym"]: x for x in ext_movers_any(list(ref), at(pd_, 16), at(pd_, 20), "sip", ref, -100, 0)}
        c = _cache["nl"] = {"ev": ev, "ref": ref, "ah": ah}
    ref, ah = c["ref"], c["ah"]
    base = {s_: (ah[s_]["last"] if s_ in ah else p_) for s_, p_ in ref.items()}
    end = min(now - timedelta(minutes=16), at(ev + timedelta(days=1), 4))
    night = {x["sym"]: x for x in ext_movers_any(list(ref), at(ev, 20), end, "boats", base, -100, 0)} if end > at(ev, 20) else {}
    def ok(x, dol):
        s_ = x["sym"]
        return (NL_MIN_UP <= x["chg"] <= 300 and x["dol"] >= dol and NL_MIN_PRICE <= x["last"] <= MAX_START_PRICE
                and not (len(s_) == 5 and s_[-1] in "WRU"))
    a = sorted((dict(x, now=(night.get(x["sym"]) or x)["last"]) for x in ah.values() if ok(x, EX_AH_DOLLARS)), key=lambda x: -x["chg"])
    n = sorted((dict(x, now=x["last"], close=ref[x["sym"]]) for x in night.values() if ok(x, EX_ON_DOLLARS)), key=lambda x: -x["chg"])
    return a, n
def send_night_list(a, n, first):
    L = []
    money = lambda v: f"{v / 1e6:.1f} مليون$" if v >= 1e6 else f"{v / 1e3:.0f} ألف$"
    if first:
        L.append("🌆 الأفتر (مقابل إغلاق السوق)")
        for x in a[:NL_N]:
            L.append(f"• {x['sym']} +{x['chg']:.0f}% | {fp(x['pc'])} ← {fp(x['last'])} | الحين {fp(x['now'])} | {money(x['dol'])}")
        if not a:
            L.append("ما فيه شي قوي")
        L += ["", "🌃 الليل (مقابل نهاية الأفتر)"]
    for x in n[:NL_N]:
        L.append(f"• {x['sym']} +{x['chg']:.0f}% | {fp(x['pc'])} ← {fp(x['last'])} | أعلى {fp(x['hi'])} | {money(x['dol'])}")
    if not n:
        L.append("ما فيه شي قوي لين الحين")
    L += ["", "👀 للمتابعة، مو دخول | الأسعار متأخرة 15 دقيقة"]
    top = list(dict.fromkeys(x["sym"] for x in (n[:2] + a[:3] + n[2:3] if first else n)))[:3]
    acts = [(f"📈 {s_}", chart(s_)) for s_ in top]
    title = "🌙 ارتفعت في الأفتر والليل" if first else "🌙 جديد في التداول الليلي: " + "، ".join(x["sym"] for x in n[:4])
    send(title, "\n".join(L), click=acts[0][1] if acts else None, priority=4 if first else 3, tags=[], actions=acts or None)
def night_list(state, uni, save):
    now = datetime.now(timezone.utc); r = now.astimezone(RIYADH)
    if not (NIGHT_LIST and r.weekday() < 5 and NL_FROM <= (r.hour, r.minute) < NL_TO):   # الليالي قبل أيام التداول
        return
    ex = state["hunter"].setdefault("ext", {})
    st = ex.get("nl") or {}
    first = st.get("day") != str(r.date())
    if first:
        st = {"day": str(r.date()), "t": 0, "seen": []}
    if time.time() - st["t"] < NL_EVERY_MIN * 60:
        return
    a, n = night_movers(uni(), now)
    fresh = n if first else [x for x in n if x["sym"] not in st["seen"]]
    log(f"🌙 أفتر {len(a)} | ليل {len(n)} | جديد {len(fresh)}")
    if first or fresh:
        send_night_list(a, fresh, first)
    st["seen"] = sorted(set(st["seen"]) | {x["sym"] for x in fresh})
    st["t"] = time.time()
    ex["nl"] = st
    save()
def ext_lists_loop(yf, state, stop_at, save):
    """🌆 أفتر أمس 11:30 ظهر الرياض، 🌃 الليل 12:20 ظهر، 📈 البريماركت 5:10 العصر — حتى والسوق مقفل"""
    if not ALPACA_KEY:
        return
    while time.time() < stop_at:
        try:
            now = datetime.now(NY)
            ex = state["hunter"].setdefault("ext", {})
            today = now.date()
            syms = None
            def uni():
                u = list(_cache.get("broad") or [])
                return u or broad_list(yf)
            # 📋 الملخص اليومي
            for at, mf, mt, lb in (SUM_AT if SUM_MODE else []):
                key = f"sum_{at[0]}"
                if now.weekday() < 5 and at <= (now.hour, now.minute) < (at[0] + 2, 0) and ex.get(key) != str(today):
                    daily_summary(yf, state, today, mf, mt, lb)
                    ex[key] = str(today)
                    save()
            # 🌙 ارتفعت في الأفتر والليل (7 الصبح الرياض)
            try:
                night_list(state, uni, save)
            except Exception as e:
                log(f"night list error: {e}")
            # 🔔 قائمة تحت 1$ قبل الافتتاح (5:25 العصر الرياض)
            if now.weekday() < 5 and SUB1_LIST_AT <= (now.hour, now.minute) < (9, 30) and ex.get("sub1") != str(today):
                send_sub1_list()
                ex["sub1"] = str(today)
                save()
            # 🏆 أفضل 3 قبل الافتتاح
            if now.weekday() < 5 and TOP3_AT <= (now.hour, now.minute) < (9, 45) and ex.get("top3") != str(today):
                syms = uni()
                rows, n_pm = pick_top3(yf, state, syms, today)
                log(f"🏆 أفضل 3: {[x[1] for x in rows]} من {n_pm}")
                send_top3(yf, rows, n_pm)
                ex["top3"] = str(today)                  # نعلّم بعد الإرسال (عشان إعادة التشغيل ما تضيّعه)
                save()
            # 👀 أسهم للمراقبة (طارت في أفتر آخر يوم تداول) — 11:00 الظهر الرياض
            if now.weekday() < 5 and WATCH_AT <= (now.hour, now.minute) < (9, 0) and ex.get("watch") != str(today):
                pd_ = today - timedelta(days=3 if today.weekday() == 0 else 1)
                syms = uni()
                ref = regular_closes(syms, pd_)
                D = lambda d, h, mi: datetime(d.year, d.month, d.day, h, mi, tzinfo=NY)
                rows = []
                for src, a_, b_, feed, rf in (
                        ("⏰ قبل الإغلاق", D(pd_, 15, 0), D(pd_, 16, 0), "sip", closes_at(syms, pd_, 15, 0)),
                        ("🌆 أفتر", D(pd_, 16, 0), D(pd_, 20, 0), "sip", ref),
                        ("🌃 ليل", D(pd_, 20, 0), D(today, 3, 40), "boats", ref)):
                    for x in ext_movers_any(syms, a_, b_, feed, rf, WATCH_MIN_UP, EX_AH_DOLLARS):
                        x["src"] = src
                        rows.append(x)
                best = {}
                for x in rows:                              # نفس السهم في أكثر من فترة: نخلي الأقوى
                    if x["sym"] not in best or x["chg"] > best[x["sym"]]["chg"]:
                        best[x["sym"]] = x
                rows = list(best.values())
                ex["watch"] = str(today)
                log(f"👀 للمراقبة: {len(rows)} سهم")
                send_watch(rows, pd_)
                save()
            # 🌆 الأفتر ماركت لليوم (أيام التداول)
            if now.weekday() < 5 and EX_AH_AT <= (now.hour, now.minute) < (9, 0) and ex.get("ah") != str(today):
                pd_ = today - timedelta(days=3 if today.weekday() == 0 else 1)     # آخر يوم تداول
                syms = uni()
                ref = regular_closes(syms, pd_)
                rows = ext_movers(syms, datetime(pd_.year, pd_.month, pd_.day, 16, 0, tzinfo=NY),
                                  datetime(pd_.year, pd_.month, pd_.day, 20, 0, tzinfo=NY), "sip", ref, EX_AH_DOLLARS)
                ex["ah"] = str(today)
                log(f"🌆 أفتر ماركت: {len(rows)} سهم")
                if EXT_SEND_AH:
                    send_ext_list("ah", rows, state)
                save()
            # 📈 الأكثر ارتفاعاً في البريماركت قبل الافتتاح
            if now.weekday() < 5 and EX_PM_AT <= (now.hour, now.minute) < (9, 30) and ex.get("pm") != str(today):
                pd_ = today - timedelta(days=3 if today.weekday() == 0 else 1)
                syms = syms or uni()
                ref = regular_closes(syms, pd_)
                rows = ext_movers(syms, datetime(today.year, today.month, today.day, 4, 0, tzinfo=NY),
                                  datetime.now(timezone.utc) - timedelta(minutes=16), "sip", ref, EX_AH_DOLLARS)
                ex["pm"] = str(today)
                log(f"📈 البريماركت: {len(rows)} سهم")
                if EXT_SEND_PM:
                    send_ext_list("pm", rows, state)
                save()
            # 🌃 الليل: من 8 مساءً آخر يوم تداول إلى 4 فجر اليوم
            if now.weekday() < 5 and (now.hour, now.minute) >= EX_ON_AT and now.hour < 9 and ex.get("on") != str(today):
                prev = today - timedelta(days=3 if today.weekday() == 0 else 1)
                syms = syms or uni()
                ref = regular_closes(syms, prev)
                rows = ext_movers(syms, datetime(prev.year, prev.month, prev.day, 20, 0, tzinfo=NY),
                                  datetime(today.year, today.month, today.day, 4, 0, tzinfo=NY), "boats", ref, EX_ON_DOLLARS)
                ex["on"] = str(today)
                log(f"🌃 الليل: {len(rows)} سهم")
                if EXT_SEND_ON:
                    send_ext_list("on", rows, state)
                save()
        except Exception as e:
            log(f"ext lists error: {e}")
        time.sleep(120)
def check_ah(yf, state, sym, d1, now):
    """🌆 شمعة قوية في الأفتر ماركت — ياهو (أسعار شبه فورية بدون حجم)"""
    nny = now.astimezone(NY)
    if nny.weekday() >= 5 or not (16 * 60 <= nny.hour * 60 + nny.minute < 20 * 60):
        return 0
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 30 or now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    ah = state["hunter"].setdefault("ah_live", {})
    today = str(nny.date())
    if ah.get("_day") != today:
        ah.clear(); ah["_day"] = today
    if sym in ah:
        return 0
    et = d1.index.tz_convert(NY)
    m = et.hour * 60 + et.minute
    tday = et.date == nny.date()
    rth = d1[tday & (m >= 9 * 60 + 30) & (m < 16 * 60)]
    aft = d1[tday & (m >= 16 * 60)]
    if not len(rth) or len(aft) < 3:
        return 0
    close = float(rth["Close"].iloc[-1])
    _, d = to_bars(aft)
    if not len(d):
        return 0
    lv = d.iloc[-1]
    o, h, l, c = (float(lv[k]) for k in ("Open", "High", "Low", "Close"))
    rg = max(h - l, 1e-9)
    elapsed = (now - d.index[-1].to_pydatetime()).total_seconds()
    mins = int((aft.index >= d.index[-1]).sum())             # كم دقيقة فيها صفقات داخل الشمعة
    need = min(BAR_MIN, int(elapsed // 60) + 1)
    if not (AH_MIN_PRICE <= c < MAX_PRICE) or c <= o:
        return 0
    up, chg = (c / o - 1) * 100, (c / close - 1) * 100
    before = aft[aft.index < d.index[-1]]
    if len(before) and float(before["High"].max()) > close * (1 + AH_CALM_BEFORE / 100):
        return 0                                   # الحركة بدأت قبل — مو أول شمعة
    if up < AH_CANDLE_UP or (c - l) / rg < AH_TOP or chg < AH_FROM_CLOSE or mins < need:
        return 0
    with _lock:
        ah[sym] = time.time()
        state["watch"][sym] = time.time()
    find_exchange(yf, sym)
    news = latest_news(yf, sym)
    send(f"🌆 شمعة قوية في الأفتر — {sym} {chg:+.0f}% | {fp(c)}", "\n".join([
        f"🕯️ شمعة 3 دقايق {up:+.1f}% (من {fp(o)} إلى {fp(c)}) — صفقات كل دقيقة",
        f"📈 فوق إغلاق الجلسة {fp(close)} بـ {chg:+.1f}%",
        "⚠️ أسعار ياهو بدون حجم — تأكد من السيولة على الشارت",
        "", news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]), click=chart(sym), priority=5, tags=["city_sunset"])
    return 1
def check_pine(yf, state, sym, d1, now):
    if only_win():                                  # يوم الإشارات الرابحة: 🔻 + 🧱 بس
        return (check_demand(yf, state, sym, d1, now) if DEM_MODE else 0) + \
               (check_supwick(yf, state, sym, d1, now) if SW_MODE else 0)
    if session(now) == "بعد الإغلاق":                # بعد 12 الليل: بداية الحركة ⚡ بس، وكل التنبيهات الثانية توقف
        return (check_launch(yf, state, sym, d1, now) if LAUNCH_MODE else 0) + \
           (check_first2m(yf, state, sym, d1, now) if F2_MODE else 0)
    if CAND_MODE or LIQ_MODE:
        return (check_ah(yf, state, sym, d1, now) if AH_LIVE else 0) + \
               (check_cand(yf, state, sym, d1, now) if CAND_MODE else 0) + \
               (check_demand(yf, state, sym, d1, now) if DEM_MODE else 0) + \
               (check_support(yf, state, sym, d1, now) if SUP_MODE else 0) + \
               (check_supwick(yf, state, sym, d1, now) if SW_MODE else 0) + \
               (check_launch(yf, state, sym, d1, now) if LAUNCH_MODE else 0) + \
               (check_break(yf, state, sym, d1, now) if BRK_MODE else 0) + \
               (check_ahmove(yf, state, sym, d1, now) if AHM_MODE else 0) + \
               (check_dropend(yf, state, sym, d1, now) if END_MODE else 0) + \
               (check_liq(yf, state, sym, d1, now) if LIQ_MODE else 0)
    if LONG_MODE:
        return check_longcandle(yf, state, sym, d1, now)
    if USH_MODE:
        return check_linked(yf, state, sym, d1, now)
    if PATTERN_MODE:
        return check_pattern(yf, state, sym, d1, now)
    if EARLY_MODE:
        return check_bottom(yf, state, sym, d1, now)          # 🚀 تأكيد الانفجار من الدعم/القاع فقط
    if HUNTER_MODE:
        return check_hunter(yf, state, sym, d1, now)
    d1 = d1.dropna(subset=["Close"])
    if len(d1) < 60:
        return 0
    if now - d1.index[-1].to_pydatetime() > timedelta(minutes=3):
        return 0
    r = pine15(d1)
    if not r:
        return 0
    pre_sig, brk_sig, s = r
    n = 0
    for kind, on in (("pre", pre_sig), ("brk", brk_sig)):
        if not on:
            continue
        with _lock:
            seen = state["pine"].setdefault(sym, {})
            if seen.get(kind) == s["bar"]:
                continue
            seen[kind] = s["bar"]
            state["watch"][sym] = time.time()
        find_exchange(yf, sym)
        news = latest_news(yf, sym)
        (alert_pine_pre if kind == "pre" else alert_pine_brk)(sym, s, news)
        n += 1
    return n
def alert_pine_pre(sym, s, news):
    lines = [
        f"💰 السعر: {fp(s['price'])} | RVOL: {s['rvol']:.2f} | RSI: {s['rsi']:.0f}",
        f"🧱 السقف: {fp(s['box_hi'])} (التجميع {fp(s['box_lo'])} — {fp(s['box_hi'])} | {s['width']:.1f}%)",
        "⏳ الانفجار متوقع خلال شمعة أو شمعتين (15m)",
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    send(f"⏳ قبل الانفجار {sym} (15m) | {fp(s['price'])}", "\n".join(lines), click=chart(sym), priority=4, tags=["hourglass"])
def alert_pine_brk(sym, s, news):
    p = s["price"]
    lines = [
        f"💰 السعر: {fp(p)} | RVOL: {s['rvol']:.2f}",
        f"🧱 كسر سقف التجميع {fp(s['box_hi'])} (التجميع {fp(s['box_lo'])} — {fp(s['box_hi'])})",
        f"🛑 وقف مقترح: {fp(s['stop'])} ({(s['stop'] / p - 1) * 100:.1f}%)",
        "",
        news_line(news),
        f"🕒 {datetime.now(RIYADH).strftime('%H:%M')} بتوقيت الرياض — {session_name()}",
    ]
    send(f"🚀 انفجار فعلي {sym} (15m) | {fp(p)}", "\n".join(lines), click=chart(sym), priority=5, tags=["rocket"])
def check(yf, state, sym, d1, now):
    if PINE_MODE:
        return check_pine(yf, state, sym, d1, now)
    n = 0
    if sym in state["pos"]:
        n += manage(yf, state, sym, d1, now)
    for kind, s in analyze(d1, now):
        if kind not in ENABLED:
            continue
        if kind == "move" and sym in state["pos"]:
            continue
        if kind == "tight":
            lo5 = low_5d(yf, sym, d1)
            if not lo5 or s["price"] > lo5 * (1 + TIGHT_NEAR_LOW / 100):
                continue                      # طالع أصلاً — مو تجميع قبل الانفجار
            days, d_hi, d_lo = daily_base(yf, sym)
            if days < LONG_BASE_DAYS or s["price"] > d_hi * 1.01:
                continue                      # لازم مسار عرضي طويل (أيام) مو ساعة بس
            s["bdays"], s["d_hi"], s["d_lo"] = days, d_hi, d_lo
        if kind in ("move", "money", "absorb", "watch", "spring", "tight"):
            mid = s.get("mid", s["price"])
            s["days"] = long_base_days(yf, sym, mid)
            if kind == "move":
                pass                          # 🚀 زخم: ما نشترط تجميع أيام
            elif kind in ("move", "spring"):
                days, d_hi, d_lo = daily_base(yf, sym)
                if days < LONG_BASE_DAYS:
                    continue                  # لازم تجميع عرضي مستقيم لأيام أو أسابيع
                s["days"], s["hi"], s["lo"] = days, d_hi, d_lo
                p = s["price"]
                if kind == "move":
                    sp = state["spring_lvl"].get(sym)
                    from_spring = bool(sp and time.time() - sp["t"] < 24 * 3600 and p >= sp["hi"] * (1 + BREAK_MIN / 100))
                    above_base = (p >= d_hi * (1 + BREAK_MIN / 100) and s.get("pre_hi", 0) <= d_hi * (1 + BREAK_MIN / 100))
                    if not (from_spring or above_base):
                        continue
                    s["from_spring"] = bool(from_spring and not above_base)
                    if s["from_spring"]:
                        s["sp_hi"] = sp["hi"]
                    if sp:
                        with _lock:
                            state["spring_lvl"].pop(sym, None)      # مستوى الـ Spring استُخدم
                    s["stop"] = (min(sp["lo"], p * 0.97) if s["from_spring"] else d_lo) * 0.99
                    risk = p - s["stop"]
                    s["t1"], s["t2"], s["t3"] = p + risk, p + 2 * risk, p + 3 * risk
                else:
                    # الشموع الخضراء لازم تكون على خط الدعم (أسفل التجميع العرضي)
                    if p > d_hi * (1 + BREAK_MIN / 100) or p < d_lo * 0.99:
                        continue
                    if s["g_lo"] > d_lo + (d_hi - d_lo) * SUPPORT_ZONE:
                        continue
                    s["stop"] = min(s["g_lo"], d_lo) * 0.99
                    with _lock:
                        state["spring_lvl"][sym] = {"hi": s["g_hi"], "lo": s["g_lo"], "t": time.time()}
                    risk = max(p - s["stop"], p * 0.01)
                    s["t1"], s["t2"] = max(d_hi, p + risk), max(d_hi, p) + risk
            if s["days"] < LONG_BASE_DAYS and daily_drop(yf, sym, mid) > DOWNTREND_MAX:
                continue                      # جاي من نزول (مو تجميع عرضي) — نتجاهله
        with _lock:
            if kind == "move":
                if time.time() - state["moves"].get(sym, 0) < MOVE_COOLDOWN_MIN * 60:
                    continue
                state["moves"][sym] = time.time()
                state["watch"][sym] = time.time()
                state["pos"][sym] = {"e": s["price"], "stop": s["stop"], "peak": s["price"], "t": time.time(),
                                     "bar": s["bar"], "boom": False, "note": s["price"]}
            elif kind == "tight":
                hour = [t for t in state["tight_hour"] if time.time() - t < 3600]
                if (time.time() - state["tight"].get(sym, 0) < TIGHT_COOLDOWN_MIN * 60
                        or time.time() - state["moves"].get(sym, 0) < MOVE_COOLDOWN_MIN * 60
                        or len(hour) >= TIGHT_MAX_PER_HOUR):
                    continue
                state["tight"][sym] = time.time()
                state["tight_hour"] = hour + [time.time()]
                state["watch"][sym] = time.time()
            elif kind == "spring":
                if time.time() - state["spring"].get(sym, 0) < SPRING_COOLDOWN_MIN * 60:
                    continue
                state["spring"][sym] = time.time()
                state["watch"][sym] = time.time()
            elif kind == "absorb":
                if time.time() - state["absorb"].get(sym, 0) < ABS_COOLDOWN_MIN * 60:
                    continue
                state["absorb"][sym] = time.time()
                state["watch"][sym] = time.time()
            elif kind == "boom":
                if time.time() - state["boom"].get(sym, 0) < BOOM_COOLDOWN_MIN * 60:
                    continue
                state["boom"][sym] = time.time()
                state["watch"][sym] = time.time()
            elif kind == "money":
                if (time.time() - state["money"].get(sym, 0) < MONEY_COOLDOWN_MIN * 60
                        or time.time() - state["moves"].get(sym, 0) < MOVE_COOLDOWN_MIN * 60):
                    continue
                state["money"][sym] = time.time()
                state["watch"][sym] = time.time()
            else:
                if state["sent"].get(sym) == s["bar"] or time.time() - state["moves"].get(sym, 0) < MOVE_COOLDOWN_MIN * 60:
                    continue
                state["sent"][sym] = s["bar"]
                state["watch"][sym] = time.time()
        find_exchange(yf, sym)
        news = latest_news(yf, sym)
        if kind == "move":
            try:
                s["rate"] = rating(yf, sym, d1, s, news)
            except Exception as e:
                log(f"rating {sym}: {e}")
        {"move": alert_move, "money": alert_money, "watch": alert_watch, "boom": alert_boom,
         "absorb": alert_absorb, "spring": alert_spring, "tight": alert_tight}[kind](sym, s, news)
        n += 1
    return n
def broad_loop(yf, state, stop_at):
    while time.time() < stop_at:
        t0 = time.time()
        syms = broad_list(yf)
        added = 0
        for i in range(0, len(syms), 300):
            chunk = syms[i:i + 300]
            try:
                data = yf.download(chunk, period="2d" if PINE_MODE else "1d", interval="1m", group_by="ticker",
                                   threads=True, progress=False, auto_adjust=False, prepost=True)
            except Exception as e:
                log(f"broad chunk failed: {e}")
                continue
            for sym in chunk:
                try:
                    d = get_frame(data, sym, len(chunk))
                    if d is None:
                        continue
                    d = d.dropna(subset=["Close"])
                    if PINE_MODE and len(d):
                        check_pine(yf, state, sym, d, datetime.now(timezone.utc))
                    if PINE_MODE and len(d):
                        d = d[d.index.tz_convert(NY).date == datetime.now(NY).date()]
                    if len(d) < 25:
                        continue
                    v, c = d["Volume"].fillna(0), d["Close"]
                    vx = float(v.iloc[-3:].max()) / max(float(v.iloc[-23:-3].mean()), 1)
                    mv = (float(c.iloc[-1]) / float(c.iloc[-4]) - 1) * 100
                    if (vx >= HOT_VOL_X or mv >= HOT_MOVE) and MIN_PRICE <= float(c.iloc[-1]) < MAX_PRICE:
                        with _lock:
                            added += sym not in state["hot"]
                            state["hot"][sym] = time.time()
                except Exception:
                    continue
        log(f"المسح الواسع: {len(syms)} سهم في {time.time() - t0:.0f}s — +{added} نشط")
        time.sleep(max(5, BROAD_EVERY_SEC - (time.time() - t0)))
def scan(yf, state):
    now = datetime.now(timezone.utc)
    day = now.astimezone(NY).strftime("%Y-%m-%d")
    with _lock:
        if state.get("day") != day:
            state.update(day=day, sent={})
        for k, t in list(state["hot"].items()):
            if time.time() - t > HOT_MINUTES * 60:
                del state["hot"][k]
        for k, t in list(state["watch"].items()):
            if time.time() - t > WATCH_DAYS * 86400:
                del state["watch"][k]
        hot = set(state["hot"]) | set(state["watch"])
    try:
        fast_screen(yf, state)
    except Exception as e:
        log(f"fast screen error: {e}")
    syms = sorted(set(universe(yf)) | hot | set(state["hot"]))
    t0, n = time.time(), 0
    for i in range(0, len(syms), 300):
        chunk = syms[i:i + 300]
        try:
            data = yf.download(chunk, period="2d", interval="1m", group_by="ticker",
                               threads=True, progress=False, auto_adjust=False, prepost=True)
        except Exception as e:
            log(f"download failed: {e}")
            continue
        now = datetime.now(timezone.utc)
        for sym in chunk:
            try:
                d = get_frame(data, sym, len(chunk))
                if d is not None:
                    n += check(yf, state, sym, d, now)
            except Exception as e:
                if not _cache.get("err_logged"):
                    _cache["err_logged"] = True
                    log(f"{sym}: {e}")
    log(f"⏱ {time.time() - t0:.0f}s | {len(syms)} سهم نشط — تنبيهات {n}")
def main():
    import yfinance as yf
    state = {"hot": {}, "sent": {}, "moves": {}, "watch": {}, "news_seen": {}, "money": {}, "boom": {}, "absorb": {}, "spring": {}, "spring_lvl": {}, "pos": {}, "tight": {}, "tight_hour": [], "pine": {}, "hunter": {}}
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        if raw.get("version") in (8, 9):
            state.update({k: raw[k] for k in ("hot", "sent", "moves", "watch", "news_seen", "money", "boom", "absorb", "spring", "spring_lvl", "day", "pos", "tight", "tight_hour", "pine", "hunter", "broad_c", "news_pend") if k in raw})
    except Exception:
        pass
    _cache["state_ref"] = state
    def save():
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(dict(state, version=9), f)
    if "--test" in sys.argv:
        send("✅ Explosion Scalper WL", "متصل وشغال — 🟡 تجميع + 🚀 بداية انفجار (3 دقايق)", priority=3)
    save()
    end_at = time.time() + RUN_MINUTES * 60
    if EXT_LISTS:
        threading.Thread(target=ext_lists_loop, args=(yf, state, end_at - 90, save), daemon=True).start()
    if TRACK_SYMS:
        threading.Thread(target=track_loop, args=(yf, state, end_at - 90, save), daemon=True).start()
    # ننتظر بداية الجلسة بدل ما نطلع (عشان نصيد أول شمعة الساعة 12 الرياض)
    wait = 0
    while not session(datetime.now(timezone.utc) + timedelta(seconds=wait)) and wait < 7 * 24 * 3600:
        wait += 60
    if wait:
        if time.time() + wait > end_at - 5 * 60:
            log(f"السوق مقفل — يفتح بعد {wait // 60} دقيقة، ننتظر ونسلّم للتشغيل الجاي")
            time.sleep(max(0, end_at - 5 * 60 - time.time()))
            save()
            return
        log(f"ننتظر فتح الجلسة بعد {wait // 60} دقيقة")
        time.sleep(max(0, wait - datetime.now(timezone.utc).second + 2))
    threading.Thread(target=broad_loop, args=(yf, state, end_at - 60), daemon=True).start()
    threading.Thread(target=news_loop, args=(yf, state, end_at - 60), daemon=True).start()
    if CAND_MODE:
        threading.Thread(target=cand_loop, args=(yf, state, end_at - 60), daemon=True).start()
    while time.time() < end_at - 40:
        if not session(datetime.now(timezone.utc)):
            log("السوق مقفل")
            break
        t0 = time.time()
        try:
            scan(yf, state)
        except Exception as e:
            log(f"error: {e}")
        with _lock:
            save()
        time.sleep(max(2, SCAN_EVERY_SEC - (time.time() - t0)))
    save()
    log("run finished")
if __name__ == "__main__":
    main()
