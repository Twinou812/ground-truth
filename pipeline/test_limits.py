"""Tries limits.py's rule on violations in EPA's shape. Needs no network.   python -I pipeline/test_limits.py"""
import datetime as dt, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import limits  # noqa: E402
fails, n = [], 0


def v(what, begin, end=None, num=None, still=False):
    d = lambda x: dt.date.fromisoformat(x) if x else None
    return {"what": what, "begin": d(begin), "end": d(end), "open": still, "v": num}


def same(what, got, want):
    global n
    n += 1
    if got != want:
        fails.append(f"{what}: got {got}, wanted {want}")


Q1, Q2 = ("2026-01-01", "2026-03-31"), ("2026-04-01", "2026-06-30")
JUN, MAR = dt.date(2026, 6, 30), dt.date(2026, 3, 31)
state = [v("nitrate", *Q2, 25), v("radium", *Q1, 66), v("arsenic", "2024-10-01", "2024-12-31", 11)]
same("the newest quarter is found for each by itself, one quarter late at most", limits.newest(state, JUN), {"nitrate": JUN, "radium": MAR})
upto = {"nitrate": JUN, "radium": MAR}
same("the newest quarter counts, the one before doesn't add its number", limits.pick([v("nitrate", *Q1, 40), v("nitrate", *Q2, 25)], upto), [{"what": "nitrate", "v": 25, "begin": "2026-04-01", "end": "2026-06-30"}])
same("radium through March still counts", limits.pick([v("radium", *Q1, 66)], upto), [{"what": "radium", "v": 66, "begin": "2026-01-01", "end": "2026-03-31"}])
same("one that stopped a quarter ago doesn't", limits.pick([v("nitrate", *Q1, 40)], upto), [])
same("an open one always counts, however old", limits.pick([v("arsenic", "2019-01-01", None, 14, True)], upto), [{"what": "arsenic", "v": 14, "begin": "2019-01-01", "end": None}])
same("no number is left out, not made up", limits.pick([v("nitrate", *Q2)], upto), [{"what": "nitrate", "begin": "2026-04-01", "end": "2026-06-30"}])
low = limits.floors({"nitrate": JUN, "radium": MAR, "arsenic": MAR}, JUN)
DEC = dt.date(2025, 12, 31)
same("only a late quarter of the radioactive ones lets the one before count", low, {"nitrate": JUN, "radium": DEC, "arsenic": MAR})
Q4 = ("2025-10-01", "2025-12-31")
same("over in the quarter before a late one counts, and says so", limits.pick([v("radium", *Q4, 39)], upto, low), [{"what": "radium", "v": 39, "begin": "2025-10-01", "end": "2025-12-31", "late": True}])
same("the newest quarter's number wins over the one before", limits.pick([v("radium", *Q4, 80), v("radium", *Q1, 66)], upto, low), [{"what": "radium", "v": 66, "begin": "2026-01-01", "end": "2026-03-31"}])
same("two quarters before a late one doesn't count", limits.pick([v("radium", "2025-07-01", "2025-09-30", 39)], upto, low), [])
YEAR = ("2025-07-01", "2026-06-30")
same("a violation filed under its whole year counts by the quarter it ends in (Missouri)", limits.newest([v("radium", *YEAR, 9.18)], JUN), {"radium": JUN})
same("and is picked with its own months", limits.pick([v("radium", *YEAR, 9.18), v("radium", "2025-04-01", "2026-03-31", 8.9)], {"radium": JUN}), [{"what": "radium", "v": 9.18, "begin": "2025-07-01", "end": "2026-06-30"}])
same("a year that ended a year ago doesn't count", limits.pick([v("radium", "2024-07-01", "2025-06-30", 6.63)], {"radium": JUN}), [])
same("half a year is neither", limits.quarter(v("radium", "2026-01-01", "2026-06-30")), None)
same("gross alpha at 15 isn't over", limits.value("alpha", "15", "PCI/L"), None)
same("nitrate comes first", [x["what"] for x in limits.pick([v("radium", *Q1, 6), v("nitrate", *Q2, 11)], upto)], ["nitrate", "radium"])
same("arsenic in mg/L becomes ppb", limits.value("arsenic", ".021", "MG/L"), 21.0)
same("a number at the limit isn't over it", limits.value("nitrate", "10", "MG/L"), None)
same("a number 702 times the limit is left out", limits.value("arsenic", "7020", "UG/L"), None)
same("a unit we don't know gives no number", limits.value("uranium", "48", "PCI/L"), None)
same("a few early reports don't make a newest quarter", limits.file_reaches([v("nitrate", *Q2, 11)] * 10 + [v("nitrate", "2026-07-01", "2026-09-30", 11)]), JUN)
print("\n".join(["FAIL"] + fails) if fails else f"PASS: {n} tries")
sys.exit(1 if fails else 0)
