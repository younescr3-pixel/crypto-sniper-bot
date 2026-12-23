import importlib.util
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
for s in ("CPHI", "FLD", "AMS", "HTCR", "JDZG", "VBIO"):
    print(s, "→", sc.info_line(s))
import yfinance as yf
for s in ("JDZG","VBIO","FLD"):
    i=yf.Ticker(s).info; print(s, i.get("currency"), i.get("financialCurrency"), i.get("totalDebt"), i.get("marketCap"))
