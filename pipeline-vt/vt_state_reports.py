"""Health violations in Vermont's own yearly reports (2021 to 2025) that EPA's file doesn't have, at community systems.

  .venv/bin/python -B -I pipeline-vt/vt_state_reports.py check                 counts, and what is missing
  .venv/bin/python -B -I pipeline-vt/vt_state_reports.py app <public/data>     puts them into VT/water-systems.json ("state_reports")

Run `app` last, after every rebuild. The reports' text (pdftotext -layout) is in data/raw/vt_violation_reports, read December 30, 2026.
A row counts as in EPA's file when EPA has the same system and violation code beginning on the same day. EPA files E. coli by the
first of the month, so for code 1A the same month counts. PFAS rows are the state's own limit, which EPA's file never has. The 2021
report doesn't say what its PFAS rows mean, so they are left out. The reports never say if a violation was fixed, so nothing here does."""
import collections, csv, io, json, re, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "data/raw/vt_violation_reports"
EPA = ROOT / "data/raw/epa_echo_sdwa/2026-12-22/SDWA_latest_downloads.zip"
PAGE = "https://dec.vermont.gov/document/{}-annual-report-public-water-systems-violations"
REPORTS = {
    2021: ("https://dec.vermont.gov/sites/dec/files/dwgwp/DW/2021VermontAnnualComplianceReportFinal.pdf", None),
    2022: ("https://dec.vermont.gov/sites/dec/files/dwgwp/DW/2022%20Annual%20Report%20on%20Public%20Water%20System%20Violations_Final.pdf", None),
    2023: (PAGE.format(2023), "2024-06"), 2024: (PAGE.format(2024), "2025-06"), 2025: (PAGE.format(2025), "2026-06"),
}
NAMES = {("02", "2456"): "Haloacetic acids (disinfection byproduct)", ("02", "2950"): "Total trihalomethanes (disinfection byproduct)",
         ("1A", "3014"): "E. coli bacteria (total coliform rule)", ("2C", "8000"): "Coliform bacteria (total coliform rule)",
         ("45", "0700"): "Groundwater rule (treatment/source problems)", ("59", "5000"): "Lead and copper (rule requirements)"}
# Which step it was, as pipeline/levels.py says it for EPA's codes: 1A, 2C, 45 and 59
STEP = {"E. coli bacteria (total coliform rule)": "germ", "Coliform bacteria (total coliform rule)": "fix", "Groundwater rule (treatment/source problems)": "defect", "Lead and copper (rule requirements)": "readings"}
PFAS = "PFAS (the state's own limit)"
day = lambda s: "%s-%02d-%02d" % (s.split("/")[2], int(s.split("/")[0]), int(s.split("/")[1]))

def read():
    out = []
    for y in REPORTS:
        code = an = ac = None; n = 0
        for l in open(TEXT / f"acr{y}.txt", errors="replace"):
            if m := re.search(r"Vio Type:\s+(\w+)\s+Vio Name:", l): code = m[1]
            elif m := re.search(r"Analyte/Group Code:\s+(\w+)\s+Analyte/Group Name:\s+(.+)", l): ac, an, n = m[1], m[2].strip(), 0
            elif m := re.match(r"\s*(VT\d{7})\s+(.+?)\s+([AI])\s+(\d+)\s+(C|NC|NTNC|NP|TNC)\s+(\d+/\d+/\d+)(?:\s+(\d+/\d+/\d+))?", l):
                out.append(dict(year=y, code=code, ac=ac, an=an, id=m[1], name=m[2], type=m[5], begin=day(m[6]), end=day(m[7]) if m[7] else None)); n += 1
            elif re.match(r"\s*VT\d{7}", l): sys.exit(f"a row that can't be read, {y}: {l}")
            elif m := re.search(r"Number of Violations:\s+(\d+)", l):
                if int(m[1]) != n: sys.exit(f"{y} {code} {an}: the report counts {m[1]}, read {n}")
                n = 0
    return out

def epa():
    have, health = set(), set()
    with zipfile.ZipFile(EPA).open("SDWA_VIOLATIONS_ENFORCEMENT.csv") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, "utf-8", errors="replace")):
            if not r["PWSID"].startswith("VT"): continue
            if m := re.match(r"\d+/\d+/\d{4}", r["NON_COMPL_PER_BEGIN_DATE"]): have.add((r["PWSID"], r["VIOLATION_CODE"], r["CONTAMINANT_CODE"] if r["VIOLATION_CODE"] == "02" else "", day(m[0])))
            if r["IS_HEALTH_BASED_IND"] == "Y": health.add(r["VIOLATION_CODE"])
    return have, health

def missing():
    have, health = epa(); out = {}
    for r in read():
        if r["type"] != "C": continue
        if r["code"] == "WS" and "PFAS" in r["an"]:
            if r["year"] == 2021: continue
            name = PFAS
        elif r["code"] in health:
            b = r["begin"][:8] + "01" if r["code"] == "1A" else r["begin"]
            if (r["id"], r["code"], r["ac"] if r["code"] == "02" else "", b) in have: continue
            name = NAMES[(r["code"], r["ac"])]     # a new kind stops here, so somebody reads it first
        else: continue
        out[(r["id"], name, r["begin"], r["end"])] = r["year"]     # the reports print one row twice (Rutland City, January 2024)
    by = collections.defaultdict(list)
    for (i, name, b, e), y in sorted(out.items(), key=lambda x: (x[0][0], x[0][2], x[0][1])): by[i].append({"contaminant": name, "begin": b, "end": e, "year": y, **({"s": [STEP[n]]} if n in STEP else {})})
    return by

if __name__ == "__main__":
    by = missing()
    print(len(by), "systems", sum(map(len, by.values())), "violations", dict(collections.Counter(v["contaminant"] for l in by.values() for v in l)))
    if sys.argv[1] == "check":
        for i, l in by.items(): print(i, [(v["contaminant"][:14], v["begin"], v["end"], v["year"]) for v in l])
    if sys.argv[1] == "app":
        p = Path(sys.argv[2]) / "VT/water-systems.json"; raw = p.read_text(); j = json.loads(raw)
        ids = {r["pwsid"] for r in j["rows"]}
        if set(by) - ids: sys.exit(f"not in the app: {set(by) - ids}")
        for r in j["rows"]:
            r.pop("state_reports", None)
            if r["pwsid"] in by:
                l = by[r["pwsid"]]
                r["state_reports"] = {"through": "2025-12-31", "reports": [{"year": y, "url": REPORTS[y][0], **({"dated": REPORTS[y][1]} if REPORTS[y][1] else {})} for y in sorted({v["year"] for v in l})],
                                      "violations": [{k: v[k] for k in ("contaminant", "begin", "end", "s") if k in v} for v in l]}
        j["meta"]["state_reports"] = {"name": "Vermont DEC, Annual Report on Public Water System Violations, 2021 to 2025", "read": "2026-12-30", "systems": len(by), "violations": sum(map(len, by.values()))}
        p.write_text(json.dumps(j, ensure_ascii=False, indent=1 if raw.startswith("{\n") else None, separators=None if raw.startswith("{\n") else ((",", ":") if '":"' in raw[:400] or '":{' in raw[:60] else None)))
        print("written", p)
