"""Reads EPA's national files once and gives each state its own rows, in data/work/US/_split/<state>/.

usage: .venv/bin/python -I pipeline-us/split.py          (needs pull.py national)

First it decides which state each system without a state's letters is in. EPA oversees most systems on tribal land itself and numbers them
by EPA region (0635..., 0904...) or NN for the Navajo Nation, and its state fields are often blank or a mailing address in another state.
So each clue votes, and tribal-assign.csv keeps every clue beside the answer:
  number   characters 3-4 are a state's FIPS code in that EPA region (true for all 99 of New Mexico's)    3 votes
  served   EPA's STATE_SERVED                                                                             3
  map      where EPA's service map draws it                                                               2
  county   EPA's COUNTY_SERVED is a county there, and in no other state of the region                     2
  mail     STATE_CODE, the mailing address                                                                1
tribal_state.csv settles the ones a person has looked up. A system no clue places is kept in the list with a blank state and reported.
"""
import collections, csv, io, json, os, re, sys, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("GT_STATE", "OK")
from common import HERE, ROOT, SPLIT, USWORK, raw, raw_or_none
from states import BY_FIPS, INFO, REGION

PWS = ["SUBMISSIONYEARQUARTER", "PWSID", "PWS_NAME", "PRIMACY_AGENCY_CODE", "PWS_ACTIVITY_CODE", "PWS_TYPE_CODE", "POPULATION_SERVED_COUNT", "PRIMARY_SOURCE_CODE", "PHONE_NUMBER", "STATE_CODE", "CITY_NAME"]
GEO = ["PWSID", "AREA_TYPE_CODE", "TRIBAL_CODE", "STATE_SERVED", "ZIP_CODE_SERVED", "CITY_SERVED", "COUNTY_SERVED"]
VIO = ["PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "CONTAMINANT_CODE", "RULE_CODE", "VIOLATION_CODE", "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE", "COMPL_PER_BEGIN_DATE",
       "COMPL_PER_END_DATE", "VIOLATION_STATUS", "CALCULATED_RTC_DATE", "ENFORCEMENT_ID", "ENFORCEMENT_ACTION_TYPE_CODE", "ENF_ACTION_CATEGORY", "ENFORCEMENT_DATE"]
LCR = ["PWSID", "SAMPLING_END_DATE", "SAMPLING_START_DATE", "SAR_ID", "CONTAMINANT_CODE", "SAMPLE_MEASURE", "UNIT_OF_MEASURE"]
norm = lambda s: re.sub(r"[^A-Z]", "", re.sub(r"\b(COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO)\b", "", (s or "").upper()))


def rows(z, member):
    return csv.DictReader(io.TextIOWrapper(z.open(member), encoding="latin-1", newline=""))


def assign(z):
    """Writes tribal-assign.csv. Returns ({number: state} for every system of any kind, {number: row} of the active community ones)."""
    num, active = {}, {}
    for r in rows(z, "SDWA_PUB_WATER_SYSTEMS.csv"):
        p = r["PWSID"]
        if r["PWS_TYPE_CODE"] == "CWS" and r["PWS_ACTIVITY_CODE"] == "A":
            active[p] = r
        if p[:2] not in INFO:
            num[p] = r
    print(f"systems without a state's letters: {len(num):,} of every kind, {sum(p in num for p in active):,} active community systems; first two characters:",
          dict(collections.Counter(p[:2] for p in num if p in active)), flush=True)
    ev = collections.defaultdict(lambda: collections.defaultdict(set))
    for r in rows(z, "SDWA_GEOGRAPHIC_AREAS.csv"):
        if r["PWSID"] in num:
            for k in GEO[2:]:
                if (r.get(k) or "").strip():
                    ev[r["PWSID"]][k].add(r[k].strip())
    tribe = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in rows(z, "SDWA_REF_CODE_VALUES.csv") if r["VALUE_TYPE"] == "TRIBAL_CODE"}
    import geopandas as gpd
    cp, _ = raw("cb_2024_us_county_500k")
    cty = gpd.read_file(f"zip://{cp}")
    names = collections.defaultdict(set)
    for f, n in zip(cty.STATEFP, cty.NAME):
        names[norm(n)].add(BY_FIPS.get(f))
    drawn = {}
    mp, _ = raw_or_none("water_system_boundaries_tribal_US.geojson")
    if mp:
        b = gpd.read_file(mp)[["PWSID", "geometry"]]
        b["geometry"] = b.geometry.make_valid().representative_point()
        j = gpd.sjoin(b.to_crs(cty.crs), cty[["STATEFP", "geometry"]], predicate="within")
        drawn = {p: BY_FIPS.get(f) for p, f in zip(j.PWSID, j.STATEFP)}
    print("systems without a state's letters on EPA's service map:", len(drawn), flush=True)
    with open(HERE / "tribal_state.csv", encoding="utf-8", newline="") as f:
        fixed = {r["pwsid"]: r["state"] for r in csv.DictReader(f)}

    out, answer = [], {}
    for p, r in sorted(num.items()):
        reg = REGION.get(p[:2], list(INFO))
        clue = {"number": BY_FIPS.get(p[2:4]) if BY_FIPS.get(p[2:4]) in reg else None}
        sv = sorted(s for s in ev[p]["STATE_SERVED"] if s in INFO)
        clue["served"] = sv[0] if len(sv) == 1 else None
        clue["map"] = drawn.get(p)
        cs = [{s for s in names.get(norm(c), ()) if s in reg} for c in ev[p]["COUNTY_SERVED"]]
        cs = set.intersection(*cs) if cs else set()
        clue["county"] = next(iter(cs)) if len(cs) == 1 else None
        clue["mail"] = r["STATE_CODE"] if r["STATE_CODE"] in INFO else None
        votes = collections.Counter()
        for k, n in (("number", 3), ("served", 3), ("map", 2), ("county", 2), ("mail", 1)):
            if clue[k]:
                votes[clue[k]] += n
        top = votes.most_common(2)
        st = fixed.get(p) or (top[0][0] if top else "")
        tie = len(top) > 1 and top[0][1] == top[1][1] and p not in fixed
        if tie:
            st = clue["number"] or clue["served"] or st
        differ = sorted({v for k, v in clue.items() if v and v != st and k != "mail"})
        answer[p] = st
        out.append({"pwsid": p, "state": st, "how": "looked up" if p in fixed else "tie" if tie else "votes" if st else "nothing says", **{k: v or "" for k, v in clue.items()}, "differs": " ".join(differ),
                    "active_community": "yes" if p in active else "no", "people": int(r["POPULATION_SERVED_COUNT"] or 0), "name": (r["PWS_NAME"] or "").strip(),
                    "tribe": "; ".join(sorted(tribe.get(c, c) for c in ev[p]["TRIBAL_CODE"])), "city": "; ".join(sorted(ev[p]["CITY_SERVED"])), "county_served": "; ".join(sorted(ev[p]["COUNTY_SERVED"])),
                    "zip_served": " ".join(sorted(ev[p]["ZIP_CODE_SERVED"])), "on_map": "yes" if p in drawn else "no"})
    SPLIT.mkdir(parents=True, exist_ok=True)
    with open(SPLIT / "tribal-assign.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]) if out else ["pwsid", "state"])
        w.writeheader()
        w.writerows(out)
    act = [x for x in out if x["active_community"] == "yes"]
    print("active community systems without a state's letters, by state:", dict(sorted(collections.Counter(x["state"] or "none" for x in act).items())))
    print("  by first four characters:", ", ".join(f"{k} {v}" for k, v in sorted(collections.Counter(f"{x['pwsid'][:4]}->{x['state'] or '?'}" for x in act).items())))
    look = [x for x in act if not x["state"] or x["how"] == "tie" or x["differs"]]
    print(f"  CHECK {len(look)} whose clues disagree, or that nothing places:")
    for x in look:
        print("   ", " | ".join(str(x[k]) for k in ("pwsid", "state", "how", "number", "served", "map", "county", "mail", "people", "name", "tribe", "city", "county_served")))
    return answer, active


class Out:
    """One open csv per state for one file name."""
    def __init__(self, name, cols):
        self.name, self.cols, self.f, self.n = name, cols, {}, collections.Counter()

    def put(self, st, vals):
        if st not in self.f:
            (SPLIT / st).mkdir(parents=True, exist_ok=True)
            fh = open(SPLIT / st / self.name, "w", encoding="utf-8", newline="")
            self.f[st] = (fh, csv.writer(fh))
            self.f[st][1].writerow(self.cols)
        self.f[st][1].writerow(vals)
        self.n[st] += 1

    def close(self):
        for st in INFO:               # a state with no rows still gets a file, so a missing file always means a broken run
            if st not in self.f:
                (SPLIT / st).mkdir(parents=True, exist_ok=True)
                (SPLIT / st / self.name).write_text(",".join(self.cols) + "\r\n")
        for fh, _ in self.f.values():
            fh.close()
        print(f"  {self.name}: {sum(self.n.values()):,} rows in {len(self.n)} states", flush=True)


def main():
    t = time.time()
    p, row = raw("SDWA_latest_downloads.zip")
    z = zipfile.ZipFile(p)
    print(f"EPA file {row['file_path']}, pulled {row['date_pulled']}", flush=True)
    answer, active = assign(z)
    where = lambda q: q[:2] if q[:2] in INFO else answer.get(q, "")

    def split(member, name, cols, keep):
        o, rd = Out(name, cols), csv.reader(io.TextIOWrapper(z.open(member), encoding="latin-1", newline=""))
        head = next(rd)
        miss = [c for c in cols if c not in head]
        if miss:
            sys.exit(f"{member}: columns not found: {miss}; it has {head}")
        ix, ip = [head.index(c) for c in cols], head.index("PWSID")
        for r in rd:
            q = r[ip]
            if keep(q):
                st = where(q)
                if st:
                    o.put(st, [r[i] for i in ix])
        o.close()

    is_active = active.__contains__
    split("SDWA_PUB_WATER_SYSTEMS.csv", "pws.csv", PWS, is_active)
    split("SDWA_GEOGRAPHIC_AREAS.csv", "geo.csv", GEO, is_active)
    split("SDWA_LCR_SAMPLES.csv", "lcr.csv", LCR, is_active)
    split("SDWA_VIOLATIONS_ENFORCEMENT.csv", "violations.csv", VIO, is_active)
    (SPLIT / "ref.csv").write_bytes(z.read("SDWA_REF_CODE_VALUES.csv"))

    o = Out("search.csv", ["PWSID", "SERIOUS_VIOLATOR", "QTRS_WITH_VIO"])
    with zipfile.ZipFile(ROOT / "pipeline-v4/raw/echo/SDWA_system_search_download.zip") as sz:
        for r in rows(sz, "SDWA_SYSTEM_SEARCH.csv"):
            if where(r["PWSID"]) and is_active(r["PWSID"]):
                o.put(where(r["PWSID"]), [r["PWSID"], r["SERIOUS_VIOLATOR"], r["QTRS_WITH_VIO"]])
    o.close()

    cols = ["PWSID", "FacilityID", "SamplePointID", "CollectionDate", "SampleEventCode", "Contaminant", "AnalyticalResultsSign", "AnalyticalResultValue"]
    o, lost = Out("ucmr5.csv", cols), collections.Counter()
    with zipfile.ZipFile(ROOT / "pipeline-v4/raw/ucmr5/ucmr5-occurrence-data.zip") as uz:
        f = io.TextIOWrapper(uz.open("UCMR5_All.txt"), encoding="latin-1")
        h = f.readline().rstrip("\n").split("\t")
        ix = [h.index(c) for c in cols]
        for line in f:
            c = line.rstrip("\n").split("\t")
            st = where(c[ix[0]])
            if st:
                o.put(st, [c[i] for i in ix])
            else:
                lost[c[ix[0]]] += 1
    o.close()
    if lost:
        print(f"  PFAS tests of {len(lost)} systems no state could be found for: {sorted(lost)[:20]}")

    # The ZIP codes each system in EPA's PFAS testing said it serves ("U.S. Postal Service ZIP Code(s) for all areas served by a PWS").
    o = Out("ucmr_zips.csv", ["PWSID", "ZIP"])
    with zipfile.ZipFile(ROOT / "pipeline-v4/raw/ucmr5/ucmr5-occurrence-data.zip") as uz:
        member = next((m for m in uz.namelist() if "zipcode" in m.lower().replace("_", "")), None)
        if member:
            f = io.TextIOWrapper(uz.open(member), encoding="latin-1")
            h = [c.strip().upper().replace("_", "") for c in f.readline().rstrip("\r\n").split("\t")]
            ip, iz, seen = h.index("PWSID"), h.index("ZIPCODE"), set()
            for line in f:
                c = [x.strip().strip('"') for x in line.rstrip("\r\n").split("\t")]
                q, zz = c[ip], c[iz][:5].zfill(5)
                if is_active(q) and where(q) and zz.isdigit() and zz != "00000" and (q, zz) not in seen:
                    seen.add((q, zz))
                    o.put(where(q), [q, zz])
        else:
            print("  CHECK: EPA's PFAS testing file has no list of ZIP codes")
    o.close()

    n = collections.Counter(where(q) or "none" for q in active)
    old = {}
    ref = HERE / "expected_counts.csv"
    if ref.exists():
        old = {r["state"]: int(r["letters"]) for r in csv.DictReader(open(ref))}
    letters = collections.Counter(q[:2] for q in active if q[:2] in INFO)
    bad = {s: (letters[s], old[s]) for s in old if letters[s] != old[s]}
    print(f"active community systems: {len(active):,} in EPA's file, {sum(v for k, v in n.items() if k != 'none'):,} given to a state, {n['none']} to none")
    print("  numbers with a state's letters against the Dec 25 recount:", "all the same" if not bad else f"DIFFERENT (now, then): {bad}")
    (SPLIT / "counts.json").write_text(json.dumps({"national": len(active), "by_state": n, "letters": letters, "source": {k: row[k] for k in ("file_path", "date_pulled", "sha256", "page_url", "file_url", "license_note")}}, indent=1))
    print(f"split in {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
