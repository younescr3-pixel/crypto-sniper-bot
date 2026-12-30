"""تجربة 🌙 بدون إرسال: يطبع الرسالة بس"""
import importlib.util, sys, time
from datetime import datetime, timezone
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
import yfinance as yf
out = []
S.send = lambda title, message, **k: (out.append(title), print("NL TITLE " + title + "\n" + message + f"\nNL bytes={len(message.encode())} acts={k.get('actions')}"))
st = {"hunter": {}}
t = time.time()
S.night_list(st, lambda: S.broad_list(yf), lambda: None)
print("NL sec", round(time.time() - t), "ref", len(S._cache["nl"]["ref"]), "ah", len(S._cache["nl"]["ah"]))
S.night_list(st, lambda: S.broad_list(yf), lambda: None)          # لازم ما يرسل (قبل 30 دقيقة)
st["hunter"]["ext"]["nl"]["t"] = 0; seen = st["hunter"]["ext"]["nl"]["seen"]; st["hunter"]["ext"]["nl"]["seen"] = seen[1:]
S.night_list(st, lambda: S.broad_list(yf), lambda: None)          # لازم يرسل الناقص بس
print("NL sends", len(out), "seen", seen)
