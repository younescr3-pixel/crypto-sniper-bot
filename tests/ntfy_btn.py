import urllib.request, json
# تنبيه تجريبي فيه أزرار تفتح دراية وسهم
body = {
  "topic": "YOUNES17",
  "title": "🧪 تجربة عوائد",
  "message": "📋 FLD\nاضغط الزر يفتح التطبيق، والصق اسم السهم في البحث",
  "actions": [
    {"action": "view", "label": "عوائد 1", "url": "awaed://"},
    {"action": "view", "label": "عوائد 2", "url": "awaedapp://"},
    {"action": "view", "label": "عوائد 3", "url": "co.awaed.app://"},
  ],
}
req = urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).read().decode())
