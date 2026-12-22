import urllib.request, json
# تنبيه تجريبي فيه أزرار تفتح دراية وسهم
body = {
  "topic": "YOUNES17",
  "title": "🧪 تجربة عوائد 2",
  "message": "📋 FLD\nاضغط الزر يفتح التطبيق، والصق اسم السهم في البحث",
  "actions": [
    {"action": "view", "label": "عوائد 4", "url": "https://awaed.co"},
    {"action": "view", "label": "عوائد 5", "url": "https://app.awaed.co"},
    {"action": "view", "label": "اختصار عوائد", "url": "shortcuts://run-shortcut?name=%D8%B9%D9%88%D8%A7%D8%A6%D8%AF"},
  ],
}
req = urllib.request.Request("https://ntfy.sh", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=20).read().decode())
