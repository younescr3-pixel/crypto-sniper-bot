import importlib.util
spec = importlib.util.spec_from_file_location("sc", "tests/v33_scanner.py"); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
sc.yahoo_reset(); print("YR reset ok")
m = sc.alpaca_movers(); print("YR movers", len(m), [x["symbol"] for x in m][:15])
import yfinance as yf
from yfinance import EquityQuery as Q
try:
    q = Q("and", [Q("eq", ["region", "us"]), Q("gt", ["percentchange", 10])])
    print("YR yahoo screen", len(yf.screen(q, size=50).get("quotes", [])))
except Exception as e:
    print("YR yahoo fail", e)
