import os, sys
os.environ["DRY"] = "1"
sys.argv = ["x"]
exec(open("tests/saudi_bot.py").read())
