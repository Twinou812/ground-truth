"""or_notices.py on a made-up page: every row is read, and a page it can't trust stops it. No internet, nothing written."""
import importlib, re, sys
from pathlib import Path
import datetime as dt
sys.path.insert(0, str(Path(__file__).resolve().parent))
n = importlib.import_module("or_notices")

def row(no, status="Open", kind="Boil Water", date="Dec 30, 2026", area="Partial"):
    return f"<tr><td>A</td><td>B</td><td><a href='inventory.php?pwsno={no}'>{no}</a></td><td>NAME &amp; CO</td><td>C</td><td>5</td><td>GW</td><td>{kind}</td><td>Loss of Pressure</td><td>{date}</td><td>{status}</td><td>{area}</td><td>All</td></tr>"

def stops(text):
    try:
        n.page_rows(text)
    except (SystemExit, ValueError):
        return True
    return False

HEAD = "<caption>Advisories currently in effect only</caption>"
got = n.page_rows(HEAD + row("00001") + row("00002", kind="Do Not Drink Water", area="System-wide"))
assert [r["PWS_Number"] for r in got] == ["00001", "00002"] and got[0]["Area_Affected"] == "Partial" and got[1]["Advisory_Type"] == "Do Not Drink Water"
assert dt.datetime.fromtimestamp(got[0]["Begin_Date"] / 1000, dt.timezone.utc).date() == dt.date(2026, 12, 30)
assert stops(HEAD), "a page with no rows is not a page with no notices"
assert stops(row("00001")), "the heading changed"
assert stops(HEAD + row("00001") + row("00002", status="Dec 31, 2026")), "a row that isn't open"
assert stops(HEAD + row("00001") + re.sub("<td>All</td>", "", row("00002"))), "a row with a column missing"
assert stops(HEAD + row("00001", date="soon")), "a date we can't read"
old = {"key": "boil_OR4100001", "url": "", "zips": {"97048": 1}, "en": {"one": "On December 27, 2026, the state's list showed a boil water notice for Town, which has a water system of its own, in place since December 23, 2026."},
       "es": {"one": "El 27 de diciembre de 2026, la lista del estado mostraba un aviso de hervir el agua para Town, que tiene su propio sistema de agua, vigente desde el 23 de diciembre de 2026."}}
f = n.ended(old, dt.date(2027, 1, 1))
assert f["key"] == "offlist_OR4100001" and f["zips"] == old["zips"] and "no longer had Town" in f["en"]["one"] and "December 27, 2026 it showed a boil water notice" in f["en"]["one"]
assert "ended on" not in f["en"]["one"] + f["en"]["note"], "the list doesn't say how it ended"
print("PASS")
