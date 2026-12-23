"""Step H: the publishing rules JOB19 applied by hand, now part of the build so a monthly refresh keeps them.

Runs after export_site.py and extras.py, on site-data/<state>/site/. The same file is in pipeline/ and pipeline-la/
(keep them identical; it reads the state from common.py).

1. water-systems.json: phone = null when population <= 500 (small systems often list an owner's own number).
2. facilities.json: OpenStreetMap / ODbL credit in meta.notes, and the OSM credit line in meta.sources.
3. Every .json / .geojson: meta.sources entries each have a name, an https url and a pulled date. A missing pulled
   date is filled from data/raw/MANIFEST.csv where the match is clear; anything still missing stops the build.
4. counties.json: meta in the app script's form (sources list with a url).
"""
import json, sys
from common import *

SITE = OUT / "site"
SMALL = 500
ODBL = ("Data center locations © OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0, "
        "https://www.openstreetmap.org/copyright. Other parts of this file come from EPA.")
OSM_CREDIT = {"name": "OpenStreetMap contributors (ODbL)", "url": "https://www.openstreetmap.org/copyright"}
COUNTIES_URL = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"


def load(n):
    return json.loads((SITE / n).read_text())


def save(n, obj):
    (SITE / n).write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def osm_pulled():
    rows = [r for r in manifest() if "data_centers_osm.geojson" in r["file_path"] and
            (r["file_path"].startswith(f"data/raw/{ST}/") or (ST == "TX" and "/LA/" not in r["file_path"]))]
    return sorted(r["date_pulled"] for r in rows)[-1] if rows else None


def main():
    qa = {}

    # 1. phones
    ws = load("water-systems.json")
    removed = already = 0
    for r in ws["rows"]:
        if (r.get("population") or 0) <= SMALL:
            if r.get("phone"):
                removed += 1
            else:
                already += 1
            r["phone"] = None
    note = f" phone is left out (null) for systems serving {SMALL} people or fewer: small systems often list an owner's own number."
    if note.strip() not in ws["meta"]["notes"]:
        ws["meta"]["notes"] += note
    save("water-systems.json", ws)
    qa["phones_removed_small_systems"] = removed
    qa["small_systems_already_without_phone"] = already

    # 2. facilities credit
    fa = load("facilities.json")
    if ODBL not in fa["meta"]["notes"]:
        fa["meta"]["notes"] = (fa["meta"]["notes"].rstrip() + " " + ODBL).strip()
    if not any(s.get("url") == OSM_CREDIT["url"] for s in fa["meta"]["sources"]):
        fa["meta"]["sources"].append({**OSM_CREDIT, "pulled": osm_pulled()})
    for s in fa["meta"]["sources"]:
        if s.get("url") == OSM_CREDIT["url"] and not s.get("pulled"):
            s["pulled"] = osm_pulled()
    save("facilities.json", fa)

    # 4. counties meta in the app script's form
    co = load("counties.json")
    m = co.get("meta", {})
    if "sources" not in m:
        name = m.pop("source", "U.S. Census Bureau cartographic boundary files, via the us-atlas package (1:10m)")
        m = {"sources": [{"name": name, "url": COUNTIES_URL}], **m}
    for s in m["sources"]:
        s.setdefault("url", COUNTIES_URL)
        # outlines come from the us-atlas npm package, not a MANIFEST download: date of our copy = build date
        s.setdefault("pulled", BUILT)
    co["meta"] = m
    save("counties.json", co)

    # 3. every file's sources
    by_url = {}
    for r in manifest():
        for u in (r["page_url"], r["file_url"]):
            by_url.setdefault(u, set()).add(r["date_pulled"])
    gaps = []
    for p in sorted(list(SITE.glob("*.json")) + list(SITE.glob("*.geojson"))):
        obj = json.loads(p.read_text())
        srcs = (obj.get("meta") or {}).get("sources")
        if not srcs:
            gaps.append(f"{p.name}: no meta.sources")
            continue
        changed = False
        for s in srcs:
            if not s.get("pulled") and len(by_url.get(s.get("url"), ())) == 1:
                s["pulled"] = next(iter(by_url[s["url"]]))
                changed = True
            for k in ("name", "url", "pulled"):
                if not s.get(k):
                    gaps.append(f"{p.name}: source {s.get('name')!r} has no {k}")
            if s.get("url") and not s["url"].startswith("https://"):
                gaps.append(f"{p.name}: source {s.get('name')!r} url is not https: {s['url']}")
        if changed:
            p.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    qa["source_gaps"] = gaps
    print("  publish:", json.dumps(qa))
    (WORK / "publish_qa.json").write_text(json.dumps(qa, indent=1))
    if gaps:
        sys.exit("publish: meta.sources gaps:\n  " + "\n  ".join(gaps))


if __name__ == "__main__":
    main()
