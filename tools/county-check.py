#!/usr/bin/env python3
"""Lists the water systems the county fallback would show for a county.

Same rule as src/lib/lookup.ts: a system counts if it serves at least 10% of
one ZIP whose main county is this one, or the water company lists that ZIP.
Run from the app folder:  python3 tools/county-check.py Bell
"""
import json, sys

county = (sys.argv[1] if len(sys.argv) > 1 else "Bell").lower().removesuffix(" county").strip()
d = "public/data/TX/"
rows = lambda f: json.load(open(d + f)).get("rows", [])
names = {s["pwsid"]: (s.get("name"), s.get("population") or 0) for s in rows("water-systems.json")}
zips = {z["zcta"] for z in rows("zcta.json") if (z.get("county_name") or "").lower().removesuffix(" county").strip() == county}
best = {}
for r in rows("zcta-water.json"):
    if r["zcta"] not in zips:
        continue
    for s in r.get("systems", []):
        if s.get("match") == "zip_listed" or (s.get("share") or 0) >= 0.1:
            p, share = s["pwsid"], s.get("share") or 0
            if p not in best or share > best[p][0]:
                best[p] = (share, r["zcta"])
print(f"{len(zips)} ZIP codes in {county.title()} County; {len(best)} systems kept:")
for p, (share, z) in sorted(best.items(), key=lambda kv: -names.get(kv[0], ("", 0))[1]):
    n, pop = names.get(p, ("(no record)", 0))
    print(f"  {n}  pop {pop}  best share {share:.2f} in ZIP {z}")
