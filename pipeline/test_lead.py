"""Tries lead.py's rule on rows in EPA's shape. Needs no network.   python -I pipeline/test_lead.py"""
import datetime as dt, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import lead  # noqa: E402
MADE, fails, n = dt.date(2026, 10, 13), [], 0


def case(what, rows, **want):
    global n
    rs = [lead.result(s, e, f, str(i + 1), v, MADE) for i, (s, e, f, v) in enumerate(rows)]
    for order in (rs, rs[::-1]):                    # the order in EPA's file must not matter
        n += 1
        got = lead.pick(order, MADE)
        o = got.get("other", {})
        flat = {"ppb": got["lead_90th_ppb"], "end": got["period_end"], "open": "open" in got, "keep": "keep" in got, "doubt": got.get("doubt"), "other": o.get("ppb"), "when": o.get("when"), "other_doubt": o.get("doubt")}
        bad = {k: (flat[k], v) for k, v in want.items() if flat[k] != v}
        if bad:
            fails.append(f"{what}: got, wanted {bad}")


# Mitchell County Utility, Texas: 23.8 in a period that isn't over, behind an ended 5.6
case("a newer result is never skipped because its period is open", [("01/01/2023", "12/31/2025", "01/06/2026", ".00556"), ("01/01/2026", "12/31/2026", "09/28/2026", ".0238")],
     ppb=23.8, end="2026-12-31", open=True, other=5.6, when="before", keep=False)
# Elsinore Estates, Alaska: the newer one is low. The old one still shows, and its advice stays.
case("a newer low result doesn't end the advice", [("01/01/2022", "12/31/2024", "03/28/2025", ".036"), ("01/01/2025", "12/31/2027", "06/19/2025", ".007")], ppb=7.0, open=True, other=36.0, when="before", keep=True)
# Fort Thomas, Arizona: the period that ends last was reported first
case("an open period isn't newest just because it ends last", [("01/01/2025", "12/31/2027", "08/15/2025", ".032"), ("01/01/2026", "06/30/2026", "05/14/2026", ".0056")], ppb=5.6, open=False, other=32.0, when="before", keep=False)
# Alpine Village, Montana: the state's records date these tests July 2024 and April 13, 2025
case("a half year tested after a three-year period was reported is newer", [("01/01/2023", "12/31/2025", "11/18/2024", ".066"), ("01/01/2025", "06/30/2025", "05/15/2025", ".002")], ppb=2.0, other=66.0, when="before", keep=True)
case("periods that overlap are unsure, and the higher one keeps the advice", [("01/01/2024", "12/31/2026", "03/01/2025", ".03"), ("07/01/2024", "06/30/2025", "08/01/2025", ".004")], ppb=4.0, other=30.0, when="unsure", keep=True)
case("not unsure when a third result settles it", [("01/01/2025", "06/30/2025", "08/01/2025", ".083"), ("07/01/2025", "12/31/2025", "11/20/2025", ".0054"), ("01/01/2025", "12/31/2025", "12/20/2025", ".0012")], ppb=1.2, other=None, keep=False)
# Dayton, Ohio: 470 and 0 for one period
DAYTON = [("01/01/2015", "12/31/2017", "08/25/2015", ".0038"), ("01/01/2018", "12/31/2020", "11/13/2018", ".004"), ("01/01/2021", "12/31/2023", "08/03/2021", "0"), ("01/01/2024", "12/31/2026", "11/17/2025", ".47"), ("01/01/2024", "12/31/2026", "08/13/2026", "0")]
case("two reports for one period: the later one leads, the other one shows, with its doubt", DAYTON, ppb=0.0, open=True, other=470.0, when="same", other_doubt=4.0, keep=False)
case("a doubtful newest result is still shown", DAYTON[:4], ppb=470.0, doubt=4.0, other=0.0, keep=False)
case("an unsure doubtful one sets no advice", DAYTON[:4] + [("07/01/2024", "06/30/2026", "08/13/2026", "0")], ppb=0.0, other=470.0, when="unsure", other_doubt=4.0, keep=False)
case("a high result among high ones isn't doubtful", [("01/01/2024", "06/30/2024", "07/10/2024", ".0865"), ("07/01/2024", "12/31/2024", "01/10/2025", ".062"), ("01/01/2025", "06/30/2025", "07/10/2025", ".152")], ppb=152.0, doubt=None, other=None)
case("two results on one side of 15 need no second line", [("01/01/2024", "12/31/2024", "01/10/2025", ".003"), ("01/01/2025", "12/31/2025", "01/10/2026", ".005")], ppb=5.0, open=False, other=None, keep=False)
case("a result from long before isn't brought up", [("01/01/1994", "06/30/1994", "03/30/2006", ".024"), ("01/01/2020", "12/31/2022", "10/01/2022", "0"), ("01/01/2023", "12/31/2025", "10/01/2025", ".001")], ppb=1.0, other=None)
case("exactly 15 is not over 15", [("01/01/2024", "12/31/2024", "01/10/2025", ".003"), ("01/01/2025", "12/31/2025", "01/10/2026", ".015")], ppb=15.0, other=None)
n += 1
if lead.pick([lead.result("01/01/1997", "12/31/1999", "03/30/2000", "1", ".008", MADE), lead.result("01/01/2000", "12/31/2000", "03/30/2001", "2", "30037", MADE)], MADE) is not None:
    fails.append("3 percent lead was shown as a result")
print("\n".join(["FAIL"] + fails) if fails else f"PASS: {n} tries")
sys.exit(1 if fails else 0)
