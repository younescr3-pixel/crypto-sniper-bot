import os, subprocess, sys
os.environ["DRY"] = "1"; os.environ["RUN_SEC"] = "50"
sys.argv = ["x"]
exec(open("tests/crypto_bot.py").read())
