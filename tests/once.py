# تشغيل فحص واحد للبوت بدون إرسال تنبيهات (للتشخيص)
import re, time, yaml
y = yaml.safe_load(open(".github/workflows/bot.yml"))
run = [s["run"] for s in y["jobs"]["scan"]["steps"] if s.get("name") == "Run radar"][0]
src = run.split("cat << 'PYEOF' > scanner.py\n", 1)[1].split("\nPYEOF", 1)[0]
src = src.replace('if __name__ == "__main__":\n    main()', "")
g = {}
exec(src, g)
g["send"] = lambda t, b, **k: print("WOULD SEND:", t)
import yfinance as yf
st = {"hot": {}, "sent": {}, "moves": {}, "watch": {}, "news_seen": {}}
t0 = time.time()
syms = g["broad_list"](yf)
print("broad list:", len(syms))
import threading
th = threading.Thread(target=g["broad_loop"], args=(yf, st, time.time() + 1))
th.start(); th.join()
print("hot after broad:", len(st["hot"]), list(st["hot"])[:20])
for i in range(4):
    g["scan"](yf, st)
    time.sleep(15)
print("done in", int(time.time() - t0), "s")
