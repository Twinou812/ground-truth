"""Download Texas NFIP claims (ZIP + year only) from OpenFEMA v3, 10000 rows a page.
Each page is saved to <dir>/page_<skip>.json so a rerun resumes. Then joins them into tx_claims.json."""
import json, sys, time, urllib.request, urllib.parse, os
from concurrent.futures import ThreadPoolExecutor
d = sys.argv[1]; os.makedirs(d, exist_ok=True)
base = "https://www.fema.gov/api/open/v3/NfipClaims"
def get(skip, count=False):
    p = {"$filter": "state eq 'TX'", "$select": "reportedZipCode,yearOfLoss", "$top": 10000, "$skip": skip, "$orderby": "id"}
    if count: p["$count"] = "true"
    url = base + "?" + urllib.parse.urlencode(p, safe="$',")
    for attempt in range(10):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return json.load(r)
        except Exception as e:
            print("retry", skip, attempt, e, flush=True); time.sleep(min(300, 15 * 2 ** attempt))
    raise SystemExit("failed at skip %d" % skip)
total = get(0, True)["metadata"]["count"]
def page(skip):
    f = os.path.join(d, "page_%07d.json" % skip)
    if os.path.exists(f): return
    rows = get(skip)["NfipClaims"]
    if len(rows) != min(10000, total - skip): raise SystemExit("short page %d: %d" % (skip, len(rows)))
    json.dump(rows, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    print("page", skip, len(rows), flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(page, range(0, total, 10000)))
rows = []
for skip in range(0, total, 10000): rows += json.load(open(os.path.join(d, "page_%07d.json" % skip)))
assert len(rows) == total
json.dump({"count": total, "pulled": time.strftime("%Y-%m-%d"), "rows": rows}, open(os.path.join(d, "..", "tx_claims.json"), "w"))
print("done", len(rows), flush=True)
