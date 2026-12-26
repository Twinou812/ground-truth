"""Factories and mines whose point may not be where they stand: an office, another county, another town. Only a list, no file of a state changes.

usage: .venv/bin/python -I pipeline-us/facility_check.py AK TX LA NM OK
Reads the points people see (release/public/data/<state>/facilities.json, else site-data) and the addresses in EPA's release file. Only those that report
releases at the site. A reason is a reason to look, not a finding: a plant can have a suite number, and a town's name can stand for a wide area.
Prints the count and writes us-results/facility-points-to-check.csv. A site found to be elsewhere goes in places/facility_points.csv with its source.
"""
import csv, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, pandas as pd
from facilities import miles

OFFICE = re.compile(r"\b(SUITE|STE|FLOOR|FL|ROOM|RM|P\.? ?O\.? ?BOX|TOWER|PLAZA)\b\.?", re.I)
MINES = {"Metal Mining", "Coal Mining"}
COUNTY_OFF, TOWN_OFF = 5, 15      # miles


def reasons(f, rec, county_miles, town_miles):
    """f: a row people see. rec: EPA's row. county_miles: from the point to the county EPA names (None: not known). town_miles: to the town EPA names."""
    out = []
    if OFFICE.search(str(rec.get("STREET ADDRESS") or "")):
        out.append("the address reads like an office")
    if f.get("industry") in MINES:
        out.append("a mine")
    if county_miles is not None and county_miles > COUNTY_OFF:
        out.append(f"{county_miles:.0f} miles from the county in EPA's record")
    if town_miles is not None and town_miles > TOWN_OFF:
        out.append(f"{town_miles:.0f} miles from the town in EPA's record")
    return out


def main(sts):
    from common import ROOT, county_key, county_keys, raw
    from states import INFO
    assert sts and all(s in INFO for s in sts), __doc__
    t = pd.read_csv(raw("tri_basic_", source="us_epa_tri")[0], low_memory=False)
    t.columns = [c.split(". ", 1)[1] if ". " in c else c for c in t.columns]
    assert "STREET ADDRESS" in t, f"no STREET ADDRESS in EPA's file: {list(t.columns)[:14]}"
    rec = {k: r_ for k, r_ in zip(t.TRIFD, t.to_dict("records"))}
    cty = gpd.read_file(f"zip://{raw('cb_2024_us_county_500k')[0]}")
    rows = []
    for st in sts:
        d = ROOT / "release/public/data" / st
        d = d if (d / "facilities.json").exists() else ROOT / "site-data" / st / "site"
        fs = [f for f in json.loads((d / "facilities.json").read_text(encoding="utf-8"))["tri"] if f["total_onsite_lbs"]]
        towns = {}
        for x in json.loads((d / "towns.json").read_text(encoding="utf-8"))["rows"]:
            towns.setdefault(county_key(x["name"]), []).append(x)
        c = cty[cty.STATEFP == INFO[st]["fips"]].to_crs(INFO[st]["crs"])
        shape = {county_key(n): g for n, g in zip(c.NAMELSAD, c.make_valid())}
        pts = gpd.GeoSeries(gpd.points_from_xy([f["lon"] for f in fs], [f["lat"] for f in fs]), crs=4326).to_crs(INFO[st]["crs"])
        n = len(rows)
        for f, p in zip(fs, pts):
            r_ = rec.get(f["id"], {})
            k = county_key(str(r_.get("COUNTY") or ""))
            now = county_keys(str(r_.get("COUNTY") or ""), shape)
            near = [g for q, g in shape.items() if q in now or not now and len(k) > 6 and (q.startswith(k) or k.startswith(q))]      # EPA cuts long names short
            by = [miles(f["lat"], f["lon"], x["lat"], x["lon"]) for x in towns.get(county_key(str(r_.get("CITY") or "")), [])]
            why = reasons(f, r_, min(p.distance(g) for g in near) / 1609.344 if near else None, min(by) if by else None)
            if why:
                rows.append({"state": st, "id": f["id"], "name": f["name"], "address": r_.get("STREET ADDRESS", ""), "city": r_.get("CITY", ""), "county": r_.get("COUNTY", ""), "lat": f["lat"], "lon": f["lon"],
                             "industry": f.get("industry", ""), "pounds": round(f["total_onsite_lbs"]), "why": "; ".join(why)})
        print(f"  {st}: {len(fs):,} that report releases, {len(rows) - n} to look at")
    rows.sort(key=lambda x: (sts.index(x["state"]), -x["pounds"]))
    p = ROOT / "us-results" / "facility-points-to-check.csv"
    p.parent.mkdir(exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["state", "id", "name", "address", "city", "county", "lat", "lon", "industry", "pounds", "why"])
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote us-results/{p.name}: {len(rows)}")


if __name__ == "__main__":
    main(sys.argv[1:])
