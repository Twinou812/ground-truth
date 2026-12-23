#!/usr/bin/env python3
"""Makes towns.json from a Census Bureau Gazetteer place file (copied from release/pipeline/make_towns.py
for Louisiana: takes the state name, and reads tab- or pipe-delimited files; the 2026 files use "|").
Standard library only.

Usage: python3 make_towns.py <NNNN_Gaz_place_SS.txt or .zip> <out towns.json> <source URL> <state name>

Get the file from https://www2.census.gov/geo/docs/maps-data/data/gazetteer/
(the newest year's folder, file NNNN_Gaz_place_48.txt.zip). Each town's county
is worked out on the phone from counties.json, so no county column is kept.
"""
import csv
import datetime
import io
import json
import sys
import zipfile

KIND = {"25": "city", "43": "town", "47": "village", "57": "community"}
DROP = {"city", "town", "village", "CDP"}


def rows(path):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            name = [n for n in z.namelist() if n.endswith(".txt")][0]
            text = z.read(name).decode("utf-8", "replace")
    else:
        text = open(path, encoding="utf-8", errors="replace").read()
    reader = csv.DictReader(io.StringIO(text), delimiter="|" if "|" in text.splitlines()[0] else "\t")
    for r in reader:
        yield {k.strip(): (v or "").strip() for k, v in r.items() if k}


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    src, out, url, state = sys.argv[1:]
    today = datetime.date.today().isoformat()
    towns = []
    for r in rows(src):
        words = r["NAME"].split()
        if len(words) > 1 and words[-1] in DROP:
            words = words[:-1]
        towns.append({
            "name": " ".join(words),
            "kind": KIND.get(r.get("LSAD", ""), "city"),
            "lat": round(float(r["INTPTLAT"]), 4),
            "lon": round(float(r["INTPTLONG"]), 4),
        })
    towns.sort(key=lambda t: t["name"])
    data = {"meta": {"built": today, "sources": [{"name": f"U.S. Census Bureau Gazetteer Files (places, {state})", "url": url, "pulled": today}]}, "rows": towns}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(towns)} places written to {out}")


if __name__ == "__main__":
    main()
