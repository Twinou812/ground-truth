"""Tries rule500.py on made-up files in the real shape, with a made-up Envirofacts. Needs no network.

  python -I test_rule500.py <the folder with older.py and water.py, like release/pipeline> <an empty folder>
"""
import contextlib, csv, importlib, io, json, re, shutil, sys, zipfile
from pathlib import Path
pipe, work = Path(sys.argv[1]), Path(sys.argv[2])
(work / "pipeline").mkdir(parents=True)
for p in pipe.glob("*.py"):
    shutil.copy(p, work / "pipeline")
shutil.copy(Path(__file__).resolve().parent / "rule500.py", work / "pipeline")
sys.path.insert(0, str(work / "pipeline"))
sys.dont_write_bytecode = True
import older, rule500 as x  # noqa: E402
fails = []
def expect(ok, what):
    print(("ok    " if ok else "WRONG ") + what)
    if not ok:
        fails.append(what)
dump = lambda j: json.dumps(j, separators=(",", ":"), ensure_ascii=False)

# --- EPA's big file and Envirofacts: the same violations, but for the ones with rule code 500, which only Envirofacts has
us = lambda d: f"{d[5:7]}/{d[8:]}/{d[:4]}" if d else ""
FORMAL = {"77"}
VIOL = []                 # system, number, contaminant, violation code, kind, letter, begin, end, rtc, action, rule
for i in range(60):
    w, q = f"NY00000{i:02}", 2022 + i % 4
    VIOL.append((w, "1", "2950", "02", "MCL", "RK"[i % 2], f"{q}-01-01", f"{q}-03-31", f"{q}-09-01" if i % 2 == 0 else None, None, "210"))
VIOL += [(f"NY00000{i:02}", "7", "2456", "02", "MCL", "K", "2022-07-01", "2022-09-30", None, None, "210") for i in range(10, 58)]
VIOL += [("NY0000001", "2", "5200", "2E", "TT", "O", "2024-10-17", None, None, None, "350"), ("NY0000002", "2", "0800", "45", "TT", "O", "2023-05-11", None, None, "77", "123"), ("NY0000004", "2", "0700", "45", "TT", "O", "2024-12-25", None, None, "78", "140"),     # 77 is an order, 78 a reminder letter
         ("NY0000003", "2", "0800", "45", "TT", "R", "2023-05-11", None, "2024-02-02", "9", "123"), ("NY0000001", "3", "3100", "21", "MCL", "R", "1999-05-01", "1999-05-31", "1999-07-01", None, "110"),
         ("NY0000007", "2", "4010", "02", "MCL", "R", "2024-04-01", "2024-06-30", "2024-08-01", None, "340"), ("NY0000008", "2", "4010", "02", "MCL", "R", "2012-04-01", "2012-06-30", "2012-08-01", None, "340"),
         ("NY0000009", "2", "2950", "02", "MCL", "R", "2004-01-01", "2004-03-31", "2005-02-01", None, "210")]
OURS = [("NY0000001", "10", "2806", "02", "MCL", "K", "2026-04-01", "2026-06-30", None, "5", "500"), ("NY0000001", "11", "2806", "02", "MCL", "K", "2026-01-01", "2026-03-31", None, None, "500"),
        ("NY0000001", "12", "1017", "02", "MCL", "R", "2025-10-01", "2025-10-31", "2025-12-24", "6", "500"), ("NY0000059", "10", None, "07", "TT", "K", "2023-10-01", "2023-12-31", None, "7", "500"),
        ("NY0000001", "13", "3000", "02", "MCL", "R", "1988-05-01", "1988-05-31", "1988-07-01", None, "500"),        # older, the same name as one the big file has
        ("NY0000004", "10", "1920", "02", "MCL", "K", "2019-01-01", "2019-03-31", None, None, "500"), ("NY0000005", "10", "1028", "02", "MCL", "R", "1909-04-01", "1909-04-30", "1909-07-01", None, "500"),
        ("NY0000006", "1", "2950", "02", "MCL", "R", "2024-01-01", "2024-03-31", "2024-09-01", None, "500"),         # the big file has this one, under another rule
        ("NY0000007", "11", "4030", "02", "MCL", "R", "2024-04-01", "2024-06-30", "2024-08-01", None, "500"), ("NY0000008", "11", "4030", "02", "MCL", "R", "2012-04-01", "2012-06-30", "2012-08-01", None, "500"),      # beside radium in the big file
        ("NY0000009", "10", "2950", "02", "MCL", "R", "2004-01-01", "2004-12-31", "2005-02-01", None, "500"),        # beside the same substance in the big file
        ("NY0000077", "1", "2805", "02", "MCL", "K", "2025-01-01", "2025-03-31", None, None, "500"),                 # an empty list so far
        ("NY9999999", "1", "2805", "02", "MCL", "K", "2025-01-01", "2025-03-31", None, None, "500"),                 # a system the report doesn't have
        ("CA0000001", "1", "4109", "02", "MCL", "K", "2024-07-01", "2024-09-30", None, None, "500"), ("PA0000001", "1", "1032", "02", "MCL", "K", "2024-07-01", "2024-09-30", None, None, "500")]
raw = work / "data/raw/echo"; raw.mkdir(parents=True)
def big(rows, flag500=None):
    s = io.StringIO(); r = csv.writer(s)
    r.writerow(["PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "CONTAMINANT_CODE", "VIOLATION_CODE", "VIOLATION_CATEGORY_CODE", "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE", "VIOLATION_STATUS", "CALCULATED_RTC_DATE", "RULE_CODE"])
    for w, n, c, vc, kind, l, b, e, rtc, act, rule in rows:
        st = {"R": "Resolved", "K": "Archived", "O": "Addressed" if act in FORMAL else "Unaddressed"}[l]
        for _ in range(2):      # one row for each enforcement action
            r.writerow([w, n, flag500 if rule == "500" else "Y", c or "", vc, kind, us(b), us(e or rtc) if l != "O" else "", st, us(rtc), rule])
    with zipfile.ZipFile(raw / "SDWA_latest_downloads.zip", "w") as z:
        z.writestr("SDWA_VIOLATIONS_ENFORCEMENT.csv", s.getvalue())
        z.writestr("SDWA_REF_CODE_VALUES.csv", "VALUE_TYPE,VALUE_CODE,VALUE_DESCRIPTION\nCONTAMINANT_CODE,1920,ODOR\nCONTAMINANT_CODE,4030,RADIUM-228\n")
(work / "data/raw/MANIFEST.csv").write_text("status,file_path,date_pulled\nok,data/raw/echo/SDWA_latest_downloads.zip,2026-12-22\n")

data = work / "release/public/data"
cname = {}
def files():
    shutil.rmtree(data, ignore_errors=True)
    (data / "NY").mkdir(parents=True)
    rows = []
    for w in sorted({v[0] for v in VIOL} | {"NY0000077"}):
        vs = []
        for v in sorted((v for v in VIOL if v[0] == w and v[6] >= "2021-12-27"), key=lambda v: v[6], reverse=True):
            is_open = v[5] == "O"; e = "open" if is_open else v[7] or v[8]
            vs.append({"contaminant": older.name(v[2], v[3], cname), "rule": "R", "begin": v[6], "end": e, "returned_to_compliance": not is_open, "status": {"R": "Resolved", "K": "Archived", "O": "Addressed" if v[9] in FORMAL else "Unaddressed"}[v[5]], "fixed": None if is_open else e})
        rows.append({"pwsid": w, "name": "Town " + w, "population": 1000 + int(w[-2:]), "violations_5y": vs})
    (data / "NY/water-systems.json").write_text(dump({"meta": {"window_start": "2021-12-27", "notes": "x"}, "rows": rows}), encoding="utf-8")
    (data / "NY/neighbors.json").write_text(dump({"meta": {}, "systems": [{"pwsid": "PA0000001", "name": "Over the line", "violations_5y": [], "state": "PA"}], "zctas": []}), encoding="utf-8")
def run(*a):
    out, code = io.StringIO(), None
    with contextlib.redirect_stdout(out):
        try:
            x.main([str(q) for q in a])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()
def older_run():
    with contextlib.redirect_stdout(io.StringIO()):
        older.main([str(data), "NY"])

asked = []
def server(url, tries=4):
    asked.append(url)
    m = re.fullmatch(r"https://data\.epa\.gov/efservice/VIOLATION/(.+?)/(COUNT|rows/(\d+):(\d+))/JSON", url)
    q = dict(zip(*[iter(m[1].replace("/%3E/", ">/").split("/"))] * 2))
    st, after = q.get("PRIMACY_AGENCY_CODE"), q.get("COMPL_PER_BEGIN_DATE>")
    rows = [v for v in (OURS if q.get("RULE_CODE") == "500" else [v for v in VIOL if v[:2] not in {o[:2] for o in OURS}] + OURS) if (not st or v[0][:2] == st) and (not after or v[6] > after)]
    if m[2] == "COUNT":
        return [{"TOTALQUERYRESULTS": len(rows)}]
    return [{"pwsid": v[0], "violation_id": v[1], "contaminant_code": v[2], "violation_code": v[3], "violation_category_code": v[4], "compliance_status_code": v[5], "compl_per_begin_date": v[6] + " 00:00:00",
             "compl_per_end_date": v[7] and v[7] + " 00:00:00", "rtc_date": v[8] and v[8] + " 00:00:00", "latest_enforcement_id": v[9], "rule_code": v[10], "viol_measure": 1} for v in rows[int(m[3]):int(m[4]) + 1]]
x.get = server

big(VIOL); files(); older_run()
one_page = x.rows_of(f"RULE_CODE/500/{x.SCOPE}", page=5)
expect(len(one_page) == len(OURS), "pages of five fit together, first and last row counted")
code, out = run("fetch", data, "NY"); print(out, code or "")
expect(not code and "COMPL_PER_BEGIN_DATE/%3E/2021-12-26/" in "".join(asked), "fetch asks from the report's first day on")
before = {f: (data / "NY" / f).read_text() for f in ("water-systems.json", "neighbors.json")}
code, out = run(data, "NY"); print(out)
expect("The same system, days and status: 112" in out and "Open: 3 and 3" in out, "the reading check takes Addressed and Unaddressed as open, and finds every one")
expect(not code and "Nothing was written" in out and all((data / "NY" / f).read_text() == t for f, t in before.items()), "without --write nothing changes")
code, out = run(data, "NY", "--write")
j = json.loads((data / "NY/water-systems.json").read_text()); S = {r["pwsid"]: r for r in j["rows"]}
was = {r["pwsid"]: r for r in json.loads(before["water-systems.json"])["rows"]}
got = [(v["contaminant"], v["begin"], v["end"], v["status"]) for v in S["NY0000001"]["violations_5y"]]
expect(not code and got[:3] == [("PFOA (a forever chemical)", "2026-04-01", "2026-06-30", "Archived"), ("PFOA (a forever chemical)", "2026-01-01", "2026-03-31", "Archived"), ("Chloride", "2025-10-01", "2025-10-31", "Resolved")] and len(got) == 5, f"the new ones are in, newest first ({got})")
expect(S["NY0000059"]["violations_5y"][0]["contaminant"] == x.NO_CODE or S["NY0000059"]["violations_5y"][1]["contaminant"] == x.NO_CODE, "one with no contaminant is named as a treatment rule")
past = S["NY0000001"]["older"]["past"]
expect([(p["contaminant"], p["n"], p["from"], p["runs"]) for p in past] == [("Coliform bacteria", 2, "1988-05-01", 2)], f"an older one joins the big file's of the same name ({past})")
expect(S["NY0000004"]["older"]["past"][0]["contaminant"] == "Odor" and S["NY0000005"]["older"]["past"][0]["from"] is None, "an older one alone, and a year that can't be right is counted without its date")
expect(S["NY0000006"] == was["NY0000006"], "one the big file has already isn't added twice")
expect(len(S["NY0000077"]["violations_5y"]) == 1 and "NY9999999" not in S, "a system with an empty list gets its first, and no system is added")
touched = {o[0] for o in OURS} - {"NY0000006", "NY0000007", "NY0000008", "NY0000009"}
expect("3 left out because the big file has the same substance from the same day {'Radium-228': 2, 'Total trihalomethanes (disinfection byproduct)': 1}" in out and all(S[w] == was[w] for w in ("NY0000007", "NY0000008", "NY0000009")), "one that stands beside the same finding in the big file isn't counted twice")
expect(all(S[w] == was[w] for w in S if w not in touched) and set(j["meta"]) == {"window_start", "notes", "older", "rule500"} and j["meta"]["rule500"]["read"] in j["meta"]["notes"], "every other system is as it was, and the day it was read is in the file")
expect(S["NY0000001"]["envirofacts"] == 4 and S["NY0000004"]["envirofacts"] == 1 and "envirofacts" not in S["NY0000006"] and "envirofacts" not in S["NY0000010"], "each system says how many came from Envirofacts")
n = json.loads((data / "NY/neighbors.json").read_text())
expect(n["systems"][0]["violations_5y"][0]["contaminant"] == "Manganese" and n["meta"]["rule500"]["added"] == 1, "a system across the state line gets its own")
keys = {tuple(v) for r in j["rows"] for v in r["violations_5y"]}
expect(len(keys) == 1, "every violation has the same fields in the same order")
again = (data / "NY/water-systems.json").read_text()
code, out = run(data, "NY", "--write"); expect(not code and (data / "NY/water-systems.json").read_text() == again and "Nothing to do" in out, "a second run changes nothing")
code = None
try:
    older_run()
except SystemExit as e:
    code = e.code
expect(bool(code) and (data / "NY/water-systems.json").read_text() == again, "older.py after it stops, and changes nothing")

# --- what must stop it
def stops(what, prepare, word):
    files(); prepare(); t = (data / "NY/water-systems.json").read_text()
    code, out = run(data, "NY", "--write")
    expect(bool(code) and word in str(code) and (data / "NY/water-systems.json").read_text() == t, f"stops: {what} ({str(code)[:150]!r})")
stops("older.py hasn't run", lambda: None, "older.py first")
day = max((work / "data/raw/rule500").glob("20*"))
def swap_file(name_, fn):
    def go():
        older_run(); p = day / name_; go.keep = (p, p.read_text()); j = json.loads(go.keep[1]); fn(j); p.write_text(json.dumps(j))
    return go
def another_status(j):      # K where the big file says Resolved, the same number and days: the same violation, and the report says the status differs
    for r in j["rows"][:6]:
        if r["compliance_status_code"] == "R":
            r["compliance_status_code"] = "K"
files(); go = swap_file("all-NY.json", another_status); go(); code, out = run(data, "NY", "--write"); go.keep[0].write_text(go.keep[1])
d = [(r["pwsid"], q["kind"], q["says"], q["letter"]) for r in json.loads((data / "NY/water-systems.json").read_text())["rows"] for q in r.get("differs", [])]
log = json.loads((work / "release/pipeline/status-differences.json").read_text())["NY"]
expect(not code and d == [(f"NY00000{i:02}", "status", "Resolved", "K") for i in (0, 2, 4)] and log["agree"] >= x.AGREE and len(log["differs"]) == 3, f"another status only counts as the same, goes in the log and in the system's own record ({d})")
def newer(j):
    for r in j["rows"][:6]:
        r["compl_per_end_date"] = "2026-09-30 00:00:00"
for what, f, fn, word in (("the two sources don't agree", "all-NY.json", newer, "agree on"), ("a new status letter", "rule500.json", lambda j: j["rows"][0].update(compliance_status_code="X"), "status letter"),
                          ):
    go = swap_file(f, fn); stops(what, go, word); go.keep[0].write_text(go.keep[1])
files(); go = swap_file("rule500.json", lambda j: j["rows"][0].update(contaminant_code="9876")); go(); code, out = run(data, "NY"); go.keep[0].write_text(go.keep[1])
expect(not code and "LOOK: codes with no name: [\"A substance EPA's list gives no name for (code 9876)\"]" in out, "a code with no name is named as one")
row = lambda **k: x.read({"pwsid": "X", "compl_per_begin_date": "2024-12-01 00:00:00", "compl_per_end_date": None, "rtc_date": None, "latest_enforcement_id": None, **k})
expect(row(compliance_status_code="R", compl_per_end_date="2024-12-31 00:00:00", rtc_date="2024-12-16 00:00:00")[1] == "2024-12-16" and row(compliance_status_code="R", compl_per_end_date="2024-12-31 00:00:00", rtc_date="2025-08-01 00:00:00")[1] == "2024-12-31", "a Resolved one ends with its period or its return to compliance, the earlier of the two")
expect(all(row(compliance_status_code="O", latest_enforcement_id=n) == ("2024-12-01", "open", "Open") for n in (None, "78")), "an open one is only called open, with or without an enforcement action")
count = x.get
x.get = lambda url, tries=4: [{"N": 99}] if "/COUNT/" in url else count(url)
code = None
try:
    x.rows_of(f"RULE_CODE/500/{x.SCOPE}")
except SystemExit as e:
    code = e.code
expect("counts 99" in str(code), "stops: the server's count and the rows differ")

# --- if the big file has them after all
big(VIOL + OURS, "N"); files(); older_run(); code, out = run(data, "NY", "--write")
expect(not code and len(json.loads((data / "NY/water-systems.json").read_text())["rows"][1]["violations_5y"]) == 5 and "with rule code 500 (by state and health mark: {('NY', 'N')" in out, "in the big file, but not marked as health: added all the same, and said")
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
