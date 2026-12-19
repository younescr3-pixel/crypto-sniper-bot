import importlib.util, sys
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("S", "tests/v33_scanner.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
print("\n".join(S.trade_lines("📈 طار اليوم من 2.10 إلى 3.20 (+52%) والحين نازل 3 شموع (-4%)", (2.52, 2.65), [(2.65, "نص"), (2.52, "نص")], 2.44, (2.94, 3.20, 3.50))))
print()
print("\n".join(S.trade_lines("🕯️ نزل بذيل", None, [(2.60, "الحين")], 2.50, (2.94, 3.20, 3.50))))
