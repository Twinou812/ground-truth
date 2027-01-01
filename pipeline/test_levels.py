"""Tries levels.py's rules on violations in EPA's shape. Needs no network.   python -I pipeline/test_levels.py"""
import datetime as dt, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import levels  # noqa: E402
LIMITS = json.loads((HERE.parent / "content/violation-limits.json").read_text(encoding="utf-8"))["limits"]
fails, n = [], 0
RA, TTHM = "Radium-226 and -228 (radioactive)", "Total trihalomethanes (disinfection byproduct)"


def v(name, measure, unit, begin="2020-01-01", st="TX", **more):
    return {"pwsid": st + "0000001", "name": name, "limit": True, "begin": dt.date.fromisoformat(begin), "measure": measure, "unit": unit, **more}


def same(what, want, *vs):
    global n
    n += 1
    levels.judge(list(vs), LIMITS)
    got = levels.together(list(vs))
    if got != want:
        fails.append(f"{what}: got {got}, wanted {want}")


same("a plain one", {"lv": 5.9}, v(RA, "5.9", "PCI/L"))
same("a range", {"lv": [5.9, 6.4]}, v(RA, "6.4", "PCI/L"), v(RA, "5.9", "PCI/L"))
same("mg/L and ug/L are the same thing in ppb", {"lv": [12, 15]}, v("Arsenic", ".012", "MG/L"), v("Arsenic", "15", "UG/L"))
same("no number", {"no": "n"}, v("Arsenic", "", "MG/L"))
same("zero is no number", {"no": "n"}, v("Arsenic", "0", "MG/L"))
same("no unit is never guessed", {"no": "u"}, v(RA, "6", ""))
same("a unit radium can't have", {"no": "w"}, v(RA, "4.87", "MG/L"))
same("ug/L filed as mg/L", {"no": "h"}, v("Arsenic", "15", "MG/L"))
same("mg/L filed as ug/L", {"no": "l"}, v("Arsenic", ".015", "UG/L"))
same("at the limit isn't over it", {"no": "l"}, v(RA, "5", "PCI/L"))
same("far over, alone", {"no": "h"}, v(RA, "76", "PCI/L"))
same("far over, and others near it", {"lv": [69, 78]}, v(RA, "78", "PCI/L"), v(RA, "69", "PCI/L"))
same("a byproduct ten times over", {"no": "h"}, v(TTHM, "0.97", "MG/L"), v(TTHM, "0.95", "MG/L"))
same("some without", {"lv": 6, "miss": 1}, v(RA, "6", "PCI/L"), v(RA, "6", ""))
same("two reasons", {"no": "m"}, v(RA, "", ""), v(RA, "6", ""))
same("arsenic under the old limit", {"lv": 60, "era": "old"}, v("Arsenic", ".06", "MG/L", "2001-01-01"))
same("arsenic of 45 when the limit was 50", {"no": "l"}, v("Arsenic", ".045", "MG/L", "2001-01-01"))
same("arsenic across the change", {"lv": [12, 60], "era": "mix"}, v("Arsenic", ".06", "MG/L", "2001-01-01"), v("Arsenic", ".012", "MG/L", "2010-01-01"))
same("trihalomethanes at a large system in 2003", {"lv": 95}, v(TTHM, ".095", "MG/L", "2003-01-01"))
same("a limit that was another one then, and isn't known here", {"no": "m"}, v("Fluoride", "5", "MG/L", "1980-01-01"))
same("California's nitrate before 2016", {"no": "c"}, v("Nitrate", "59", "MG/L", "2015-10-01", "CA"))
same("and after", {"lv": 14}, v("Nitrate", "14", "MG/L", "2016-01-01", "CA"))
same("another state's before 2016", {"lv": 14}, v("Nitrate", "14", "MG/L", "2015-10-01"))
same("uranium in pCi/L keeps its unit", {"lv": 34, "lu": "pCi/L"}, v("Uranium", "34", "PCI/L"))
same("germs have none, and say why", {"s": ["germ"]}, v("Coliform bacteria", "0", ""))
tt = lambda name, *codes: [{**v(name, "", ""), "limit": False, "code": c} for c in codes]
same("a treatment rule says which step", {"s": ["treat"]}, *tt("Surface water treatment", "41"))
same("lead and copper, as Monroe County's", {"s": ["install"]}, *tt("Lead and copper (rule requirements)", "58"))
same("the most common step first", {"s": ["tell", "install"]}, *tt("Lead and copper (rule requirements)", "58", "65", "65"))
same("a pipe list's name says it", {}, *tt("Pipe list, late or not made public (not a lead test)", "2E"))
same("a code we don't know", {"s": ["unknown"]}, *tt("Treatment rule (EPA's record doesn't say which)", "07"))
same("a state's own limit", {"lv": 135, "lu": "ppb", "lm": 50}, v("Manganese", 0.135, "MG/L", code500="1032", state_mcl=0.05))
same("PFOS in ug/L with a limit of 10 is a mistake in the unit", {"no": "w"}, v("PFOS (a forever chemical)", 12, "UG/L", code500="2805", state_mcl=10))
same("PFOS in ng/L", {"lv": 12, "lu": "ppt", "lm": 10}, v("PFOS (a forever chemical)", 12, "NG/L", code500="2805", state_mcl=10))
print(f"{n} tried, {len(fails)} failed", *fails, sep="\n  ")
sys.exit(bool(fails))
