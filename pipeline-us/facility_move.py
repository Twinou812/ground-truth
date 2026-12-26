"""Moves one factory in a live state's facilities.json to the place that places/facility_points.csv gives for it. The live files hold corrections made after they
were built, so they aren't built again: only that site's lat and lon change, in place, and everything else is compared with how it was.

usage: .venv/bin/python -I pipeline-us/facility_move.py release/public/data/TX 7693WBGLKP1775C [--write]
"""
import copy, csv, json, sys
from pathlib import Path

TABLE = Path(__file__).resolve().parent / "places" / "facility_points.csv"
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def move_one(data, table, fid):
    """A copy of the file with the one site at its place."""
    x = [r for r in table if r["id"] == fid]
    assert len(x) == 1 and x[0]["lat"], f"{fid} has no place in {TABLE.name}"
    at = [i for i, f in enumerate(data["tri"]) if f["id"] == fid]
    assert len(at) == 1, f"{fid} is in the file {len(at)} times"
    now = copy.deepcopy(data)
    now["tri"][at[0]].update(lat=round(float(x[0]["lat"]), 4), lon=round(float(x[0]["lon"]), 4))
    a, b = copy.deepcopy(data), copy.deepcopy(now)
    for d in (a, b):
        d["tri"][at[0]].pop("lat"), d["tri"][at[0]].pop("lon")
    assert a == b, "something else changed"
    return now


def main(folder, fid, write):
    p = Path(folder) / "facilities.json"
    text = p.read_text(encoding="utf-8")
    old = json.loads(text)
    assert dump(old) == text, "facilities.json isn't written the way the pipeline writes it"
    with open(TABLE, encoding="utf-8", newline="") as f:
        now = move_one(old, list(csv.DictReader(f)), fid)
    a, b = (next(f for f in d["tri"] if f["id"] == fid) for d in (old, now))
    print(f"  {fid} {a['name']}: {a['lat']}, {a['lon']} -> {b['lat']}, {b['lon']}; the other {len(old['tri']) - 1:,} factories and everything else are the same")
    if write:
        p.write_text(dump(now), encoding="utf-8")
    print("  written" if write else "  nothing written (no --write)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--write"]
    if len(args) != 2:
        sys.exit(__doc__)
    main(*args, "--write" in sys.argv)
