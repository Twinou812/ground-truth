"""Rebuilds New Mexico's well tests and nothing else: site-data/NM/site/wells-grid.json. For a correction in wells.py that shouldn't touch the other files.

usage: .venv/bin/python -I pipeline-nm/wells_only.py [another wells-grid.json, whose rows must come out the same]

Says how many results are counted that weren't before, and which squares change. The arsenic model part must not change, or it stops and writes nothing to site/.
"""
import collections, json, shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_site, wells
from common import OUT, WORK

SITE, KEEP = OUT / "site", ("arsenic", "fluoride", "nitrate", "sulfate", "uranium")


def rows(p):
    return {r["id"]: r for r in json.loads(Path(p).read_text(encoding="utf-8"))["rows"]}


def unread():
    p = WORK / "wells_qa.json"
    return json.loads(p.read_text())["rows_unknown_code_or_unit"] if p.exists() else {}


def main(argv):
    old, before = rows(SITE / "wells-grid.json"), unread()
    wells.main()
    after = unread()
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        export_site.SITE, export_site.topo_outputs = Path(t), lambda *a: None
        export_site.put = lambda name, meta, **body: (Path(t) / name).write_text(json.dumps({"meta": meta, **body}, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        qa = (WORK / "export_qa.json").read_bytes() if (WORK / "export_qa.json").exists() else None
        export_site.main()
        if qa:
            (WORK / "export_qa.json").write_bytes(qa)
        new = rows(Path(t) / "wells-grid.json")
        gone = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        print("results left out because their substance or unit wasn't recognized:", sum(before.values()), "before,", sum(after.values()), "now")
        for k in gone:
            print(f"  {k}: {before.get(k, 0)} -> {after.get(k, 0)}")
        change = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
        n = lambda rs: collections.Counter({a: sum(r[a]["samples"] for r in rs.values() if a in r) for a in KEEP})
        print(f"squares: {len(old)} before, {len(new)} now, {len(change)} changed; samples in them by substance:", {a: (n(old)[a], n(new)[a]) for a in KEEP})
        for k in change:
            print(f"  {k}:", "; ".join(f"{a} {(old.get(k) or {}).get(a)} -> {(new.get(k) or {}).get(a)}" for a in KEEP if (old.get(k) or {}).get(a) != (new.get(k) or {}).get(a)) or "other fields")
        if set(old) - set(new) or any(old[k].get("arsenic_model_p") != new[k].get("arsenic_model_p") for k in old):
            sys.exit("wells_only: a square went missing or the arsenic model changed. site/ was not written.")
        if argv:
            other = rows(argv[0])
            differ = [k for k in set(new) | set(other) if new.get(k) != other.get(k)]
            print(f"the same as {argv[0]}: {not differ}", differ[:10])
            if differ:
                sys.exit("wells_only: the rows differ from the other build's. site/ was not written.")
        shutil.copy(Path(t) / "wells-grid.json", SITE / "wells-grid.json")
        print("wrote", SITE / "wells-grid.json")


if __name__ == "__main__":
    main(sys.argv[1:])
