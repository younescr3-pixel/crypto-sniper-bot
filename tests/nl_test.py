import importlib.util, sys, yfinance as yf
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
for s in sys.argv[1:] or ["ASPI", "INHD"]:
    print(s, "\n".join(S.news_levels(yf, s)))
