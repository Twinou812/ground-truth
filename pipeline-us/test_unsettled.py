import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from unsettled import WORDS, listed, number, settle

T = {"1": {"A": {"match": "overlap", "share": .4}, "B": {"match": "overlap", "share": .1}}, "2": {"A": {"match": "overlap", "share": .2}, "C": {"match": "overlap", "share": .1}}}
R = [{"state": "XX", "pwsid": "B", "do": "tie", "zip": "2", "places_en": "in x", "places_es": "en x", "basis": "list", "people": "0.6"}]
todo = lambda do, z="", p="", place="": {"zip": z, "pwsid": p, "do": do, "place": place, "why": "why"}
first = lambda rows, z: max(listed(rows, T)[z].items(), key=lambda x: number(x[1]))[0]

def test_open_on_a_tie():
    rows, said = settle("XX", R, T, [todo("open", "2")], "d")
    assert len(rows) == 1 and rows[0]["places_en"] == WORDS[0] and rows[0]["people"] == "0.6" and first(rows, "2") == "B"

def test_open_on_the_map():
    rows, _ = settle("XX", R, T, [todo("open", "1")], "d")
    assert [(r["do"], r["people"]) for r in rows if r["zip"] == "1"] == [("untie", ""), ("tie", .4)] and first(rows, "1") == "A"
    assert listed(rows, T)["1"]["B"] == T["1"]["B"]

def test_cut():
    rows, _ = settle("XX", R, T, [todo("cut", p="A", place="1,2")], "d")
    assert [(r["do"], r["zip"], r["places_en"]) for r in rows if r["pwsid"] == "A"] == [("cut", "", "1,2")]

def test_stops():
    for bad in (todo("off", "2", "Z"), todo("off", "2", "C"), todo("open", "9"), todo("what")):
        try:
            settle("XX", R, T, [bad], "d")
        except ValueError:
            continue
        raise AssertionError(bad)

def test_off_takes_the_row_and_the_map():
    rows, _ = settle("XX", R, T, [todo("off", "1", "A")], "d")
    assert "A" not in listed(rows, T)["1"] and "A" in listed(rows, T)["2"]

def test_words():
    assert "may also serve" in WORDS[0] and "es posible" in WORDS[1]

if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); n += 1
    print(n, "passed")
