import importlib.util
spec = importlib.util.spec_from_file_location("scanner", "tests/v33_scanner.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
S.send("🧪 فحص الاتصال", "إذا وصلتك هالرسالة، ntfy رجع يشتغل ✅", priority=3, tags=["white_check_mark"])
