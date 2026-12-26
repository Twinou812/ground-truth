"""usage: python -I pipeline-us/test_live_places.py     (made-up rows; no files read)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_places import change, choose

row = lambda q, c="Old", f="48001", lat=30.0, lon=-100.0: {"zcta": q, "lat": lat, "lon": lon, "county_fips": f, "county_name": c}
live = {"TX": {q: row(q) for q in ("1", "2", "3", "4", "5")}, "LA": {"9": row("9")}}
said = lambda q, st="TX", c="Old", f="48001", lat="", lon="", mi="", far="", now=30.0: {"state": st, "zcta": q, "people": "1000", "county_now": "Old", "county": c, "county_fips": f, "people_there": "0.8",
    "lat_now": str(now), "lon_now": "-100.0", "lat": lat, "lon": lon, "miles_moved": mi, "far_land": far}
rows = [said("1", c="New", f="48003"), said("2", lat="30.2", lon="-100.1", mi="15.1"), said("3", lat="30.05", lon="-100.0", mi="4.0"), said("4", c="New", f="48003", lat="30.05", lon="-100.0", mi="4.0"),
        said("5", c="New", f="48003"), said("9", st="LA", c="New", f="22003"), said("77", c="New", f="48003")]
t = choose(rows, live, ["TX"], {"5"})
assert [x["zcta"] for x in t] == ["1", "2", "4"], t
print("ok another county, or 10 miles and more; not a small move, one moved by hand, another state, or one the live files don't have")
assert (t[0]["county"], t[0]["lat"]) == ("New", 30.0) and (t[1]["county"], t[1]["lat"]) == ("Old", "30.2") and (t[2]["county"], t[2]["lat"]) == ("New", "30.05")
print("ok with another county the point comes along, however little it moves")
new, did = change(list(live["TX"].values()), {x["zcta"]: x for x in t})
assert did == ["1", "2", "4"] and new[2] == row("3") and new[1] == row("2", lat=30.2, lon=-100.1) and new[0] == row("1", "New", "48003")
assert change(new, {x["zcta"]: x for x in t})[1] == []
print("ok only the county and the point change, and a second time nothing")
for bad in (said("1", now=31.0), said("1", far="9 sq mi", c="New", f="48003")):
    try:
        choose([bad], live, ["TX"])
    except AssertionError:
        continue
    raise SystemExit("it should have stopped")
print("ok it stops when the live files changed since, or when land lies far from the people")
print("live places: 4 passed")
