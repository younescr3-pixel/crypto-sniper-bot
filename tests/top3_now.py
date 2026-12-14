"""يرسل قائمة 🏆 أفضل 3 الحين (يدوي)"""
import importlib.util, yfinance as yf
from datetime import datetime
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
uni = S.broad_list(yf)
print("universe", len(uni), flush=True)
state = {"hunter": {}}
rows, n = S.pick_top3(yf, state, uni, datetime.now(S.NY).date())
print("top3", [(round(x[0], 2), x[1]) for x in rows], "from", n, flush=True)
S.send_top3(yf, rows, n)
