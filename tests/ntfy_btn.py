import urllib.request, json
# تنبيه تجريبي فيه أزرار تفتح دراية وسهم
body = {
  "topic": "YOUNES17",
  "title": "🧪 تجربة 2 | FLD",
  "message": "📋 FLD\nاضغط الزر يفتح التطبيق، والصق اسم السهم في البحث",
  "actions": [
    {"action": "view", "label": "1 دراية", "url": "derayah://stock/FLD"},
    {"action": "view", "label": "2 دراية", "url": "derayah://symbol?symbol=FLD"},
    {"action": "view", "label": "3 دراية", "url": "derayah://trade?symbol=FLD&market=US"},
  ],
}
req = urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).read().decode())
