"""Tests for address_ties.py on made-up land. Asks no server, writes nothing. usage: .venv/bin/python -B -I pipeline-sd/test_address_ties.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import address_ties as A
from shapely.geometry import box
M = A.MILE
areas = {"1": box(0, 0, M, M), "2": box(10 * M, 0, 11 * M, M)}
lines = {"far": box(10 * M, 0, 11 * M, M), "near": box(3.9 * M, 0, 4.5 * M, M), "hand": box(10 * M, 0, 11 * M, M)}
t = lambda **k: k
ties = {"1": {"far": t(match="zip_listed"), "near": t(match="zip_listed"), "none": t(match="zip_listed"), "hand": t(match="zip_listed", places=["in X"]), "map": t(match="overlap", share=.0)},
        "2": {"far": t(match="overlap", share=.5), "hand": t(match="overlap", share=.1)}}
assert [(q, p, round(m)) for q, p, m in A.wrong(ties, areas, lines)] == [("1", "far", 9)], "only the one whose outline is far, never a tie by the map or by hand"
rows = A.keep_rows(ties, areas, lines, {("near", "9")}, "Dec 29, 2026")
assert [(r["pwsid"], r["zip"], r["do"], r["people"]) for r in rows] == [("near", "1", "tie", ""), ("none", "1", "tie", "")]
assert "2.9 miles" in rows[0]["basis"] and "no outline" in rows[1]["basis"] and all(r["places_en"] and r["places_es"] for r in rows)
assert [r["pwsid"] for r in A.keep_rows(ties, areas, lines, {("near", "1")}, "x")] == ["none"], "a row that is there already isn't made twice"
try:
    A.wrong({"1": {"far": t(match="zip_listed")}}, areas, lines)
except ValueError as e:
    assert "far" in str(e)
else:
    raise AssertionError("a system must not lose its last ZIP area")
print("ALL GOOD")
