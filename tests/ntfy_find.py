import json, urllib.request, sys
key = sys.argv[1]; since = sys.argv[2] if len(sys.argv) > 2 else "12h"
r = urllib.request.urlopen(f"https://ntfy.sh/YOUNES17/json?poll=1&since={since}", timeout=30).read().decode()
for line in r.splitlines():
    m = json.loads(line)
    if m.get("event") == "message" and key in (m.get("title") or ""):
        print("TITLE", m["time"], m.get("title")); print(m.get("message")); print("----")
