import json, urllib.request, sys
since = sys.argv[1] if len(sys.argv) > 1 else "2h"
r = urllib.request.urlopen(f"https://ntfy.sh/YOUNES17/json?poll=1&since={since}", timeout=30).read().decode()
for line in r.splitlines():
    m = json.loads(line)
    if m.get("event") == "message":
        print(m["time"], m.get("title"))
