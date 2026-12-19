import urllib.request, json, time
U = {
 "binance": "https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT",
 "okx": "https://www.okx.com/api/v5/market/tickers?instType=SPOT",
 "kucoin": "https://api.kucoin.com/api/v1/market/allTickers",
 "gate": "https://api.gateio.ws/api/v4/spot/tickers",
 "mexc": "https://api.mexc.com/api/v3/ticker/24hr",
 "bybit": "https://api.bybit.com/v5/market/tickers?category=spot",
}
for k, u in U.items():
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()
        print(k, "OK", len(r), f"{time.time()-t:.1f}s")
    except Exception as e:
        print(k, "FAIL", str(e)[:80])
