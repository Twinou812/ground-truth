"""Gives violations that aren't about anything found in water their own name, in a state's published water-systems.json.

usage: .venv/bin/python -I pipeline/rule_names.py <state> [site dir]     (default site dir: site-data/<state>/site)

EPA marks some violations health-based though nobody tested water for them:
- 5200 with violation code 2E: the list of pipes every community system owed by October 16, 2024, late or not made public (EPA's guidance to the
  states on the Lead and Copper Rule Revisions, October 2024, Table 4-1). The files called it "Lead and copper (rule requirements)".
- 0400 with violation code 12: the system had no operator with the license the state asks for. The files called it "Filter backwash rule".
water.py gives new builds these names. This does it for files that are already built, so nothing else in them changes. It looks each one up in
EPA's own file by system and begin date: a violation whose code there is anything else keeps its name and is listed. Running it twice changes nothing
the second time.
"""
import collections, csv, io, json, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_tribal import ROOT, dump
from check_violations import day, sdwa_zip
from water import NOT_WATER as NAMES

OLD = {"5200": "Lead and copper (rule requirements)", "0400": "Filter backwash rule"}
RULE = {"5200": "Lead and Copper Rule Revisions"}           # 5000, the older lead rule, had the same name and keeps it
NOTE = " Violations about a late pipe list (EPA's code 5200, violation code 2E) or an operator's license (0400, 12) are named as that: neither is a test of the water."


def main(argv):
    if not argv:
        sys.exit(__doc__)
    st = argv[0].upper()
    p = (Path(argv[1]) if len(argv) > 1 else ROOT / "site-data" / st / "site") / "water-systems.json"
    text = p.read_text(encoding="utf-8")
    ws = json.loads(text)
    if dump(ws) != text:
        sys.exit(f"rule_names {st}: {p.name} isn't written the way the pipeline writes it. Nothing was written.")
    which = lambda v: next((c for c, n in OLD.items() if v["contaminant"] == n and v["rule"] == RULE.get(c, v["rule"])), None)
    want = {(r["pwsid"], c, v["begin"]) for r in ws["rows"] for v in r["violations_5y"] if (c := which(v))}
    codes = collections.defaultdict(set)
    if want:
        with zipfile.ZipFile(sdwa_zip()) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open("SDWA_VIOLATIONS_ENFORCEMENT.csv"), encoding="latin-1")):
                if r["CONTAMINANT_CODE"] in OLD and r["IS_HEALTH_BASED_IND"] == "Y" and (b := day(r["NON_COMPL_PER_BEGIN_DATE"])):
                    k = (r["PWSID"], r["CONTAMINANT_CODE"], b.isoformat())
                    if k in want:
                        codes[k].add(r["VIOLATION_CODE"])
    done, left, systems = collections.Counter(), [], collections.defaultdict(set)
    for r in ws["rows"]:
        for v in r["violations_5y"]:
            c = which(v)
            if not c:
                continue
            found = codes.get((r["pwsid"], c, v["begin"]), set())
            name = NAMES.get((c, next(iter(found)))) if len(found) == 1 else None
            if name:
                v["contaminant"] = name
                done[name, "open" if v["end"] == "open" else "closed"] += 1
                systems[name].add(r["pwsid"])
            else:
                left.append((r["pwsid"], c, v["begin"], sorted(found)))
    for name in NAMES.values():
        only = sum(1 for r in ws["rows"] if r["violations_5y"] and all(v["contaminant"] == name for v in r["violations_5y"]))
        print(f"rule_names {st}: {name}: {done[name, 'open'] + done[name, 'closed']} renamed at {len(systems[name])} systems, {done[name, 'open']} open; the only thing on record for {only} systems")
    print(f"rule_names {st}: {len(left)} kept their name, because EPA's file has another code or none for them", left[:20])
    if done:
        if NOTE not in ws["meta"]["notes"]:
            ws["meta"]["notes"] += NOTE
        p.write_text(dump(ws), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
