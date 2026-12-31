"""Nevada's mines and military ranges that EPA's release file has at a town, an office or another range. nv_points.csv has where a public map or record shows each
one, and how many miles from there EPA's point may be. A site farther off gets a row in pipeline-us/places/facility_points.csv; build.py then moves it. The others
stay where EPA has them, with no row.

usage, from ~/projects/ground-truth: .venv/bin/python -I pipeline-nv/nv_points.py [--write]     says how far each is off; --write adds the rows. It never adds one twice
       .venv/bin/python -I pipeline-nv/nv_points.py after                                       after build.py: is each one where it should be?
"""
import csv, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv.pop(sys.argv.index("--root") + 1)) if "--root" in sys.argv else HERE.parent
TABLE = ROOT / "pipeline-us" / "places" / "facility_points.csv"
MOVES = 3      # facilities.py moves a point only when it is farther off than this


def miles(a, b, c, d):
    h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def main(after=False, write=False):
    d = ROOT / "site-data" / "NV" / "site"
    tri = {f["id"]: f for f in json.loads((d / "facilities.json").read_text(encoding="utf-8"))["tri"]}
    towns = json.loads((d / "towns.json").read_text(encoding="utf-8"))["rows"]
    ours = list(csv.DictReader((HERE / "nv_points.csv").open(encoding="utf-8", newline="")))
    text = TABLE.read_text(encoding="utf-8")
    have = {r["id"] for r in csv.DictReader(text.splitlines())}
    new, bad, gone, lb = [], [], [], 0
    for x in ours:
        f = tri.get(x["id"])
        if not f:
            gone.append(x["name"])
            continue
        off = miles(f["lat"], f["lon"], float(x["lat"]), float(x["lon"]))
        t = min(towns, key=lambda t: miles(f["lat"], f["lon"], t["lat"], t["lon"]))
        if x["id"] in have:      # it has its row: facilities.py moves it when it is over 3 miles off
            say = "WRONG PLACE" if off > MOVES else "has its row, and stands right"
        else:
            say = "WRONG PLACE" if off > max(float(x["far"]), MOVES) else "fine"
        print(f'{x["id"]} | {f["name"]} | ours: {x["name"]} | {f["total_onsite_lbs"] or 0:,.0f} pounds | {f["lat"]}, {f["lon"]} | {off:.1f} miles from its place | {miles(f["lat"], f["lon"], t["lat"], t["lon"]):.1f} miles from {t["name"]} | {say}')
        if say == "WRONG PLACE":
            bad.append(x["id"])
            lb += f["total_onsite_lbs"] or 0
            if x["id"] not in have:
                new.append(x)
    print("not in EPA's file this year:", gone or "none")
    print(f"WRONG PLACE: {len(bad)} sites, {lb:,.0f} pounds: {bad or 'none'}")
    if after:
        sys.exit(1 if bad else 0)
    if write and new:
        with TABLE.open("a", encoding="utf-8", newline="") as o:
            if not text.endswith("\n"):
                o.write("\n")
            w = csv.writer(o, lineterminator="\n")
            w.writerows([x["id"], x["name"], x["lat"], x["lon"], x["basis"]] for x in new)
    print(f"rows {'added' if write else 'to add'}: {len(new)} {[x['name'] for x in new]}")


if __name__ == "__main__":
    main("after" in sys.argv, "--write" in sys.argv)
