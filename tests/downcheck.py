import sys, yaml, yfinance as yf
y = yaml.safe_load(open(".github/workflows/bot.yml"))
run = [s["run"] for s in y["jobs"]["scan"]["steps"] if s.get("name") == "Run radar"][0]
src = run.split("cat << 'PYEOF' > scanner.py\n", 1)[1].split("\nPYEOF", 1)[0].replace('if __name__ == "__main__":\n    main()', "")
g = {}; exec(src, g)
for sym in sys.argv[1:]:
    px = float(yf.Ticker(sym).fast_info["last_price"])
    print(sym, "price", round(px, 3), "days in base", g["long_base_days"](yf, sym, px), "drop vs 10d high %", round(g["daily_drop"](yf, sym, px), 1))
