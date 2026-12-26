"""After a build: one block per state for the report, what each state can't show, sizes, and a ZIP code to state index.

usage: .venv/bin/python -I pipeline-us/summary.py [states...] [--brief]      (default: every state that is built)

Writes us-results/: SUMMARY.md, CANT-SHOW.md, sizes.csv, zip-state.json, and for each state unplaced-XX.csv and names-to-check-XX.csv.
"""
import collections, csv, gzip, json, os, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
sys.path.insert(0, str(HERE))
from states import INFO, LIVE, LOWER48, ORDER, TERRITORIES
RES = ROOT / "us-results"


def main(argv):
    brief = "--brief" in argv
    argv = [a for a in argv if not a.startswith("--")]
    out = lambda s: ROOT / ("us-compare" if s in LIVE else "site-data") / s
    done = [s for s in ORDER + LIVE if (out(s) / "site" / "zcta-water.json").exists() and (ROOT / "data/work/US" / s / "build.log").exists() and "BUILT " + s in (ROOT / "data/work/US" / s / "build.log").read_text()]
    sts = argv or done
    RES.mkdir(exist_ok=True)
    S, H, sizes, far, how = [], [], [], [], collections.defaultdict(lambda: [0, 0])
    for st in [s for s in sts if s in done]:
        d, w = out(st) / "site", ROOT / "data/work/US" / st
        load = lambda n: json.loads((d / n).read_text(encoding="utf-8"))
        work = lambda n: json.loads((w / n).read_text(encoding="utf-8")) if (w / n).exists() else {}
        ws, zc, zw, hz, wg, fa = (load(n) for n in ("water-systems.json", "zcta.json", "zcta-water.json", "zcta-hazards.json", "wells-grid.json", "facilities.json"))
        wq, lq, xq, fq, hq, pq, welq = (work(n) for n in ("water_qa.json", "lands_qa.json", "extras_qa.json", "facilities_qa.json", "hazards_qa.json", "points_qa.json", "wells_qa.json"))
        rows, nz = ws["rows"], len(zc["rows"])
        with open(out(st) / "unplaced.csv", encoding="utf-8", newline="") as f:
            un = list(csv.DictReader(f))
        with open(out(st) / "names-to-check.csv", encoding="utf-8", newline="") as f:
            nm = list(csv.DictReader(f))
        for n in ("unplaced", "names-to-check"):
            shutil.copy(out(st) / f"{n}.csv", RES / f"{n}-{st}.csv")
        name_of = {r["pwsid"]: r["name"] for r in rows}
        far += [{"state": st, "name": name_of.get(x["pwsid"], ""), **x} for x in work("far_maps.json") or []]
        for x in work("placed_by_town.json") or []:
            how[x[5]][0] += 1
            how[x[5]][1] += x[2]
        raw = gz = 0
        for p in sorted(d.glob("*.json")):
            b = p.read_bytes()
            g = len(gzip.compress(b, 6))
            sizes.append([st, p.name, len(b), g])
            raw, gz = raw + len(b), gz + g
        zwz = {r["zcta"] for r in zw["rows"] if r["systems"]}
        tested = [c for c in wg["rows"] if any(k in c for k in ("arsenic", "fluoride", "nitrate", "sulfate", "uranium"))]
        pm = sum(any(x["value"] is not None for x in r["pm25"]) for r in hz["rows"])
        house = sum(bool(r["housing"]) for r in hz["rows"])
        nomap = [r for r in rows if not r.get("boundary_type")]
        trib = [r for r in rows if r["pwsid"][:2] not in INFO]
        tu = [u for u in un if u["tribal"] == "yes"]
        S.append(f"""## {st} {INFO[st]['name']}
- Water: {len(rows):,} systems, {sum(r['population'] for r in rows):,} people; {len(rows) - len(nomap):,} with a map, {wq.get('community_links', 0)} links from the state's table, {len(work('placed_by_town.json') or [])} placed by town, {len(un)} in no ZIP area ({sum(int(u['people']) for u in un):,} people; {sum(int(u['people']) > 0 and int(u['violations_5y']) > 0 for u in un)} with people and a violation in five years)
- Tribal: {len(trib)} systems ({sum(r['population'] for r in trib):,} people), {wq.get('tribal_with_map', 0)} with a usable map, {len(tu)} to place ({sum(int(u['people']) for u in tu):,} people); maps not used: {len(wq.get('map_off_tribal_land', []))} off tribal land, {len(wq.get('map_outside_state', []))} outside the state, {len(wq.get('map_far_from_county', []))} more than 8 km from the county EPA gives ({len(wq.get('map_far_from_county_kept', []))} more like that kept, to look at)
- Tribal systems with no map: {lq.get('placed_by_table', 0)} rows in the state's table placed, {lq.get('placed_by_record', 0)} tied by the names in EPA's record (tribal-auto.csv)
- ZIP areas: {nz:,}, {len(zwz):,} with a water system ({len(zwz) / nz:.0%}); points moved {len(pq.get('moved', {}))}, outside the simplified outline {len(pq.get('outside', []))}
- Wells: {len(tested):,} squares with tests, {welq.get('wells_used', 0):,} wells; rows with an unknown substance or unit {sum((welq.get('rows_unknown_code_or_unit') or {}).values()):,}
- Places: {len(fa['tri'])} factories ({len(fq.get('tri_without_location', []))} more have no location), {len(fa['superfund'])} Superfund sites, {len(fa['data_centers'])} data centers; {len(load('fires.json')['fires']) if (d / 'fires.json').exists() else 'no'} fires; {len(lq.get('lands', {}))} tribal lands, {lq.get('chapters_touching_state', 0)} Navajo chapters
- PFAS: {xq.get('pfas', {}).get('rows', 0)} systems tested, {xq.get('pfas', {}).get('over_4ppt', 0)} over 4 ppt. Flood claims kept: {xq.get('flood_claims', {}).get('claims_kept', 0):,} of {xq.get('flood_claims', {}).get('claims', 0):,}
- Air: {pm:,} ZIP areas with fine particles. Home age: {house:,}. FEMA tracts matched: {hq.get('FEMA ratings: share of tracts matched')}
- Names to check: {len(nm)}. Size: {raw / 1e6:.1f} MB, {gz / 1e6:.2f} MB sent""")
        h = []
        if un:
            h.append(f"{len(un)} of {len(rows):,} water systems ({sum(int(u['people']) for u in un):,} people) can't be tied to a ZIP code from EPA's records" + (f", {len(tu)} of them on tribal land" if tu else "") + ". They are named in their county, not hidden.")
        if len(nomap) == len(rows):
            h.append("EPA's service map has no water system here.")
        if nz - len(zwz):
            h.append(f"{nz - len(zwz):,} of {nz:,} ZIP code areas have no community water system on EPA's map. Most homes there likely use wells or haul water, or their system is one of those not on the map.")
        if st not in LOWER48:
            h.append("Fine particles (soot and smoke): none. CDC's estimates stop at the lower 48 states.")
            h.append("Chance of arsenic in private wells: none. The USGS model stops at the lower 48 states.")
        elif pm < nz:
            h.append(f"Fine particles are missing for {nz - pm} ZIP code areas.")
        if not house:
            h.append("Home age (lead paint): none. The yearly Census survey doesn't cover this territory.")
        elif nz - house:
            h.append(f"Home age is missing for {nz - house} ZIP code areas, most with few or no homes.")
        if not hq.get("FEMA ratings: share of tracts matched"):
            h.append("Heat, flood, hurricane and wildfire ratings: none. FEMA's index has no data here.")
        else:
            for k, words in (("heat_wave", "heat"), ("riverine_flooding", "inland flood"), ("coastal_flooding", "coastal flood"), ("hurricane", "hurricane"), ("wildfire", "wildfire")):
                c = hq.get(f"{k} ratings") or {}
                none = sum(v for q, v in c.items() if q in ("Insufficient Data", "Not Applicable", "No Rating"))
                if c and none == sum(c.values()):
                    h.append(f"FEMA gives no {words} rating here ({', '.join(c)}).")
        if len(tested) < 10:
            h.append(f"Well tests: only {len(tested)} areas have 3 or more tested wells in the national database.")
        if not xq.get("pfas", {}).get("rows"):
            h.append("PFAS: EPA's 2023 to 2025 testing has no results here.")
        if fq.get("tri_without_location") or fq.get("superfund_without_location"):
            h.append(f"{len(fq.get('tri_without_location', []))} factories and {len(fq.get('superfund_without_location', []))} Superfund sites have no location in EPA's files, so they can't show near a home.")
        if not xq.get("flood_claims", {}).get("claims"):
            h.append("Flood insurance claims: none on record in FEMA's list.")
        h.append("Not in this shared build, for any state: the state's own boil notices and water use limits, state PFAS tests, oil and gas wells, old mines, and any grade the state gives its systems.")
        H.append(f"## {st} {INFO[st]['name']}\n" + "\n".join("- " + x for x in h))
    (RES / "SUMMARY.md").write_text("\n\n".join(S) + "\n", encoding="utf-8")
    (RES / "CANT-SHOW.md").write_text("# What each state can't show, from the shared build\nWritten by pipeline-us/summary.py from the built files.\n\n" + "\n\n".join(H) + "\n", encoding="utf-8")
    far.sort(key=lambda x: (x["used"], -x["people"]))
    with open(RES / "far-maps.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["state", "pwsid", "name", "people", "km", "county", "drawn_by", "zips_it_gave_epa", "used"])
        w.writeheader()
        w.writerows(far)
    with open(RES / "sizes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["state", "file", "bytes", "gzip_bytes"])
        w.writerows(sizes)

    # which state a ZIP code is in: every ZIP area is in one state, by most of its land
    of, twice = {}, []
    for st in done:
        for r in json.loads((out(st) / "site/zcta.json").read_text(encoding="utf-8"))["rows"]:
            if r["zcta"] in of:
                twice.append((r["zcta"], of[r["zcta"]], st))
            of[r["zcta"]] = st
    by3 = collections.defaultdict(collections.Counter)
    for q, st in of.items():
        by3[q[:3]][st] += 1
    main_ = {k: c.most_common(1)[0][0] for k, c in sorted(by3.items())}
    exc = {q: st for q, st in sorted(of.items()) if main_[q[:3]] != st}
    (RES / "zip-state.json").write_text(json.dumps({"note": "zip3: the state most ZIP areas with these first three digits are in. except: the ones that are in another state. Built from " + str(len(done)) + " states.", "zip3": main_, "except": exc}, separators=(",", ":")))
    # systems whose service area reaches into a neighbor state's ZIP areas: the app has to look these up across states
    links = collections.defaultdict(list)
    for st in done:
        p = ROOT / "data/work/US" / st / "border_links.json"
        for x in json.loads(p.read_text()) if p.exists() else []:
            links[x["zcta"]].append({"state": st, "pwsid": x["pwsid"], "share": x["share"]})
    (RES / "border-links.json").write_text(json.dumps({"note": "ZIP area: systems of another state whose service area covers part of it (at least 0.5% of the ZIP area or 5% of the service area), from EPA's service map.", "zctas": dict(sorted(links.items()))}, separators=(",", ":")))
    big = sum(any((x["share"] or 0) >= 0.05 for x in v) for v in links.values())
    border = f"Across state lines: {sum(map(len, links.values())):,} system and ZIP pairs in {len(links):,} ZIP areas ({big} where a neighbor's system covers 5% or more)"
    if brief:
        print("\n".join(s.split("\n")[0] + " | " + s.split("\n")[1][2:] for s in S))
    else:
        print("\n\n".join(S))
        print("\n# Can't show\n" + "\n\n".join(H))
    tot = collections.defaultdict(lambda: [0, 0])
    for st, n, b, g in sizes:
        tot[n][0] += b
        tot[n][1] += g
    print(f"\nSizes, {len({s[0] for s in sizes})} states: {sum(s[2] for s in sizes) / 1e6:.0f} MB, {sum(s[3] for s in sizes) / 1e6:.1f} MB sent compressed; " + ", ".join(f"{n} {b / 1e6:.1f}/{g / 1e6:.1f}" for n, (b, g) in sorted(tot.items(), key=lambda x: -x[1][0])))
    print(f"ZIP areas in one state each: {len(of):,}; in two: {twice[:10]}; first three digits shared by two states: {sum(len(c) > 1 for c in by3.values())}, {len(exc)} ZIP codes listed one by one")
    print(border)
    print("Placed without a map: " + "; ".join(f"by {k}: {n:,} systems, {q:,} people" for k, (n, q) in sorted(how.items(), key=lambda x: -x[1][1])))
    off = [x for x in far if x["used"] == "no" and x["drawn_by"] != "EPA's model"]
    print(f"Maps more than 8 km from EPA's county (far-maps.csv): {len(far)}; not used: {sum(x['used'] == 'no' for x in far)}, of them drawn by a state or utility: {len(off)}")
    for x in off:
        print(f"  {x['state']} {x['pwsid']} {x['name']}: {x['people']:,} people, {x['km']} km from {x['county']}")
    print("not built yet:", " ".join(s for s in ORDER if s not in done) or "none")


if __name__ == "__main__":
    main(sys.argv[1:])
