"""The checker's rules on made-up pages and lines. No internet. python3 -I tools/notice-checker/test_checker.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import checker as c


def stops(f, *a):
    try:
        f(*a)
    except c.Unreadable:
        return True
    return False


R = lambda name, day="2026-12-30", kind="boil", id=None: c.row(name, kind, day, id, place="Pierce")
I = lambda text, ids=(), key="k", url="u": {"key": key, "ids": list(ids), "url": url, "text": text, "short": text}
SRC = {"state": "WA"}
def texts(rows, items, names={}, settled={}):
    f, same, un = c.compare(SRC, rows, items, names, settled)
    return " ".join(t for _, t in f), same, len(un)

# the same on both sides
t, same, un = texts([R("Oak Hill")], [I("Is your water from Oak Hill? Boil it. A notice since December 30, 2026.")]); assert (t, same, un) == ("", 1, 0)
# a notice that left the list, and one that the app doesn't have
t, same, un = texts([R("Elm")], [I("Oak Hill: boil, since December 30, 2026")]); assert "not on the state's list" in t and "doesn't prove that it ended" in t and un == 1
# a new notice at a place we have: the date differs
t, _, _ = texts([R("Oak Hill", "2026-12-31")], [I("Oak Hill: boil, since December 30, 2026")]); assert "Different date" in t
# boil became do not drink
t, _, _ = texts([R("Oak Hill", kind="do not drink")], [I("Oak Hill: boil, since December 30, 2026")]); assert "Different kind" in t
# one of three places in a line left the list
t, _, _ = texts([R("Elm")], [I("Two places: Elm, boil, since December 30, 2026, and Oak since May 1, 2026")]); assert "May 1, 2026" in t
# a name never matches by a guess: part of a word, or a near name
assert texts([R("Elm")], [I("Elmwood: boil, since December 30, 2026")])[2] == 1
assert texts([R("Elm HOA")], [I("Elm Owners: boil, since December 30, 2026")])[2] == 1
assert texts([R("Elm HOA")], [I("Elm Owners: boil, since December 30, 2026")], {"Elm HOA": "Elm Owners"})[1] == 1
# a number on both sides beats the name
assert texts([R("OLD NAME", id="OR4100001")], [I("New Name: boil, December 30, 2026", ["OR4100001"])])[1] == 1
# a settled one stays settled only for its own date
assert texts([R("Elm")], [], settled={"Elm|2026-12-30": "x"})[2] == 0 and texts([R("Elm", "2026-12-31")], [], settled={"Elm|2026-12-30": "x"})[2] == 1

# pages that changed are doubts
for f in (c.wa, c.oregon, c.massachusetts, c.mississippi, c.arkansas, c.new_mexico, c.rhode_island):
    assert stops(f, "<html>We moved</html>"), f
head = "Action Recommended Date Issued "
wa = lambda *x: head + "<tr>" + "".join(f"<td>{y}</td>" for y in x) + "</tr>"
assert c.wa(wa("Pierce", "Elm", "12/30/2026", "Boil Water", "", "1", ""))[0]["date"] == "2026-12-30"
assert stops(c.wa, wa("Pierce", "Elm", "12/30/2026", "Flush First", "", "1", "")) and stops(c.wa, wa("Pierce", "Elm", "soon", "Boil Water", "", "1", "")) and stops(c.wa, wa("Pierce", "Elm", "12/30/2026", "Boil Water"))
ms = "<h2>Active Notices</h2><p>{}</p><a>Elm Water</a><p>View notice details</p><p>Issued: December 17, 2026</p><p>County: Hinds</p><h2>Released Notices</h2>"
assert c.mississippi(ms.format(1))[0]["name"] == "Elm Water" and stops(c.mississippi, ms.format(2))


class Web:
    def __init__(self, body): self.body = body
    def get(self, url): return self.body, {}

import tempfile
with tempfile.TemporaryDirectory() as d:
    d = Path(d); (d / "pages").mkdir()
    src = {"state": "MO", "name": "n", "page": "u", "reader": "missouri", "app_names": "all"}
    one = '{"system_name":"Elm","issue_date":"2026-12-30T00","pws_id":"MO1"}'
    go = lambda body, before={}: c.check_list(src, Web(body.encode()), d, before, [I("Elm: boil, since December 30, 2026", ["MO1"])], {})
    assert go(f"[{one}]")[1] == []
    assert stops(go, "[]"), "an empty list is a doubt, not an all clear"
    assert stops(go, "<html>error</html>"), "a page that isn't the list"
    assert stops(go, f"[{one}]", {"lists": {"MO": [1, 2, 3]}}), "a list that lost more than half"
    # the app's line vanished
    assert any(k == c.DOUBT for k, _ in c.check_list(src, Web(f"[{one}]".encode()), d, {}, [], {})[1])
    # a changed file, and a page that stayed
    f = c.check_page("u", Web(b"%PDF-1"), {})[0]
    assert c.check_page("u", Web(b"%PDF-1"), {"pages": {"u": f}})[1] == [] and c.check_page("u", Web(b"%PDF-2"), {"pages": {"u": f}})[1]
    assert stops(c.check_page, "u", Web(b"<html><script>load()</script></html>"), {})

# a site that says no
w = c.Web({"nh.us": "no", "env.nm.gov/surface": "no"}, {})
assert w.barred("https://www4.des.state.nh.us/x") and w.barred("https://www.env.nm.gov/surface-water") and not w.barred("https://www.env.nm.gov/drinking") and not w.barred("https://notnh.us.com/")
print("PASS")
