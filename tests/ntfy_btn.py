import urllib.request, json
# تنبيه تجريبي فيه أزرار تفتح دراية وسهم
body = {
  "topic": "YOUNES17",
  "title": "🧪 تجربة | FLD",
  "message": "📋 FLD\nاضغط الزر يفتح التطبيق، والصق اسم السهم في البحث",
  "actions": [
    {"action": "view", "label": "افتح دراية", "url": "derayah://"},
    {"action": "view", "label": "افتح سهم", "url": "sahm://"},
    {"action": "copy", "label": "انسخ FLD", "value": "FLD"},
  ],
}
req = urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).read().decode())
