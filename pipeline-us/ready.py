"""Which states can be built now: everything pull.py gets for them is on this machine. Reads only.

usage: .venv/bin/python -I pipeline-us/ready.py            one line a state
       .venv/bin/python -I pipeline-us/ready.py --list     only the ones ready and not built, in states.ORDER, on one line (for build.py)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import ROOT, rows
from pull import CHARS
from states import INFO, LOWER48, ORDER


def main(argv):
    here = {Path(r["file_path"]).name for r in rows() if (ROOT / r["file_path"]).exists()}
    ready, wait, built = [], {}, []
    for st in ORDER:
        log = ROOT / "data/work/US" / st / "build.log"
        if log.exists() and f"BUILT {st}" in log.read_text() and (ROOT / "site-data" / st / "site" / "zcta-water.json").exists():
            built.append(st)
            continue
        need = {"service areas": f"water_system_boundaries_{st}.geojson", "flood claims": f"nfip_claims_{st}.json", "fires": f"wfigs_perimeters_{st}.geojson", "well places": f"wqp_stations_{st}_wells.zip"}
        if st in LOWER48:
            need["fine particles"] = f"pm25_tract_annual_{st}_2021_2022.csv"
        miss = [k for k, n in need.items() if n not in here]
        if f"wqp_results_{st}_wells.zip" not in here and any(f"wqp_results_{st}_part{i}.zip" not in here for i in range(len(CHARS))):
            miss.append("well tests")
        if miss:
            wait[st] = miss
        else:
            ready.append(st)
    if "--list" in argv:
        print(" ".join(ready))
        return
    print("built:", " ".join(built) or "none")
    print("ready:", " ".join(ready) or "none")
    for st, m in wait.items():
        print(f"waiting: {st} {INFO[st]['name']}: {', '.join(m)}")


if __name__ == "__main__":
    main(sys.argv[1:])
