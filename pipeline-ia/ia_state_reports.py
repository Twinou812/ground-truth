"""Health violations in Iowa's own report for 2025 that neither of EPA's public files has, at community systems.

  .venv/bin/python -B -I pipeline-ia/ia_state_reports.py check                 reads the report's text and EPA's file, and compares them again
  .venv/bin/python -B -I pipeline-ia/ia_state_reports.py app <public/data>     puts the rows into IA/water-systems.json ("state_reports")

Run `app` last, after every rebuild. The report is the Iowa DNR's "2025 Iowa Public Drinking Water Program Annual Compliance Report" of June 2026, saved by hand as a PDF on December 30, 2026
(the site answers scripts with a bot check, so nothing here asks it for anything). Its text (pdftotext -layout) is in data/raw/ia_compliance_report/2025.txt. Appendix B lists every violation with a number.
EPA's number for the same violation is the state's last five digits, without zeros in front, and then the year: 202503301 is 330125. All 948 rows were matched that way, and every kind of health violation at community
systems was compared: 11 rows were missing from EPA's big download. One of them, Anamosa's 202502942 (treatment technique, radium), is in EPA's other database, Envirofacts, as 294225, and pipeline/rule500.py already
brings it in. The ten below are in neither. Lead and copper results over an action level are no violation in EPA's files, and are in its lead file instead.
The report gives the last day of each period and no first day. A limit on haloacetic acids is worked out for each quarter, so the first day here is the first day of the quarter it ends in. Autumn Ridge's is the first of the
month, as EPA's file has it for the same kind of violation at Vern Acres. For all ten the report's newest action is "NOV Issued": the state sent a notice of violation. None says "Compliance Achieved".
Only the report for 2025 was read. Earlier years were not compared, and the page says so."""
import csv, io, json, re, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
TEXT = ROOT / "data/raw/ia_compliance_report/2025.txt"
EPA = ROOT / "data/raw/epa_echo_sdwa/2026-12-22/SDWA_latest_downloads.zip"
URL = "https://www.iowadnr.gov/environmental-protection/water-quality/water-supply-engineering/annual-compliance-report"
HAA, TCR = "Haloacetic acids (disinfection byproduct)", "Coliform bacteria (total coliform rule)"
ROWS = [("IA2742076", HAA, "2025-01-01", "2025-03-31", (202501599, 202501600)), ("IA2742076", HAA, "2025-04-01", "2025-06-30", (202503278, 202503280)),
        ("IA2742076", HAA, "2025-07-01", "2025-09-30", (202503281, 202503288)), ("IA2742076", HAA, "2025-10-01", "2025-12-31", (202600287, 202600288)),
        ("IA7950097", HAA, "2025-01-01", "2025-01-30", (202501293,)), ("IA7709601", TCR, "2025-09-01", "2025-09-30", (202600001,))]


def check():
    text = TEXT.read_text(errors="replace")
    ids = {(i, str(int(str(n)[4:])) + str(n)[2:4]) for i, _, _, _, ns in ROWS for n in ns}
    for i, name, _, end, ns in ROWS:
        y, m, d = end.split("-")
        for n in ns:
            line = [l for l in text.splitlines() if str(n) in l]
            assert len(line) == 1 and f"{int(m)}/{int(d)}/{y}" in line[0], (i, n, line)
    with zipfile.ZipFile(EPA).open("SDWA_VIOLATIONS_ENFORCEMENT.csv") as f:
        for r in csv.DictReader(l for l in io.TextIOWrapper(f, "utf-8", errors="replace") if l.startswith(('"SUB', "SUB")) or "IA2742076" in l or "IA7950097" in l or "IA7709601" in l):
            assert (r["PWSID"], r["VIOLATION_ID"]) not in ids, ("EPA's file has it now", r["PWSID"], r["VIOLATION_ID"])
    print("ok: ten rows are in the report and not in EPA's file")


def app(data):
    p = Path(data) / "IA/water-systems.json"
    j = json.loads(p.read_text(encoding="utf-8"))
    by = {}
    for i, name, b, e, ns in ROWS:
        by.setdefault(i, []).extend({"contaminant": name, "begin": b, "end": e, **({"s": ["check"]} if name == TCR else {})} for _ in ns)
    assert set(by) <= {r["pwsid"] for r in j["rows"]}
    for r in j["rows"]:
        r.pop("state_reports", None)
        if r["pwsid"] in by:
            r["state_reports"] = {"through": "2025-12-31", "notice": True, "reports": [{"year": 2025, "url": URL, "dated": "2026-06"}], "violations": by[r["pwsid"]]}
    j["meta"]["state_reports"] = {"name": "Iowa DNR, 2025 Iowa Public Drinking Water Program Annual Compliance Report", "read": "2026-12-30", "systems": len(by), "violations": sum(map(len, by.values()))}
    p.write_text(json.dumps(j, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print("state's report:", {k: len(v) for k, v in by.items()})


if __name__ == "__main__":
    check() if sys.argv[1] == "check" else app(sys.argv[2])
