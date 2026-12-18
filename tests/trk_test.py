import importlib.util, sys, yfinance as yf
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
S.send = lambda t, m, **k: print("SEND:", t, "\n" + m + "\n")
st = {"hunter": {}, "watch": {}}
S.track_one(yf, st, "WFF", lambda: None)
st["hunter"]["trk"]["WFF"]["ut"] -= 3600
S.track_one(yf, st, "WFF", lambda: None)
print(st["hunter"]["trk"])
