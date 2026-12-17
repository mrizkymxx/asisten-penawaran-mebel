"""Deploy Worker asisten-mebel + set secret dari .env Hermes (tanpa mencetak rahasia)."""
import json, os, subprocess, urllib.request
ENV = "C:/Users/M RIZKY/AppData/Local/hermes/.env"
e = {}
for l in open(ENV, encoding="utf-8"):
    if "=" in l and not l.startswith("#"):
        k, v = l.split("=", 1); e[k.strip()] = v.strip().strip('"')
tok = e["CLOUDFLARE_API_TOKEN"]
req = urllib.request.Request("https://api.cloudflare.com/client/v4/accounts", headers={"Authorization": "Bearer " + tok, "User-Agent": "Mozilla/5.0"})
acc = json.load(urllib.request.urlopen(req))["result"][0]["id"]
env = dict(os.environ, CLOUDFLARE_API_TOKEN=tok, CLOUDFLARE_ACCOUNT_ID=acc, WRANGLER_SEND_METRICS="false", CI="1")
w = ["npx.cmd", "--yes", "wrangler@4"]
r = subprocess.run(w + ["deploy"], cwd="C:/cfw/asisten-mebel", env=env, capture_output=True, text=True, timeout=400)
print(r.returncode, r.stdout[-1200:], r.stderr[-1500:])
if r.returncode == 0:
    s = subprocess.run(w + ["secret", "put", "SANDBASE_API_KEY"], cwd="C:/cfw/asisten-mebel", env=env, input=e["SANDBASE_API_KEY"],
                       capture_output=True, text=True, timeout=200)
    print("secret", s.returncode, s.stdout[-300:], s.stderr[-500:])
