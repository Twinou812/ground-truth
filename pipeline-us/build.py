"""Builds states from the downloads. Nothing here uses the internet.

usage: .venv/bin/python -I pipeline-us/build.py OK AK AZ [--jobs 3] [--built 2026-12-25]
       .venv/bin/python -I pipeline-us/build.py ALL

Each state runs by itself, so one that fails doesn't stop the others. Its log is data/work/US/<state>/build.log.
Then: check.py (against EPA's own file), summary.py (one line a state, and what each can't show).
"""
import concurrent.futures as cf, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def one(st):
    """Runs in its own process, with GT_STATE set."""
    import warnings
    warnings.filterwarnings("ignore", category=UserWarning)
    import geography, lands, water, wells, facilities, hazards, export_site, extras, publish, by_town, names_check
    for step in (geography, lands, water, wells, facilities, hazards, export_site, extras, publish):
        t = time.time()
        print(f"== {step.__name__}", flush=True)
        step.main()
        print(f"   {time.time() - t:.0f}s", flush=True)
    print("== by_town", flush=True)
    by_town.main(names_only=st in ("TX", "LA"))
    print("== names_check", flush=True)
    names_check.main()
    print("BUILT", st, flush=True)


def main(argv):
    from states import INFO, ORDER
    if argv[:1] == ["--one"]:
        return one(argv[1])
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    jobs, built = int(opt("--jobs", 3)), opt("--built", "")
    sts = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--jobs", "--built"))]
    sts = ORDER if sts == ["ALL"] else sts
    assert sts and all(s in INFO for s in sts), __doc__
    from fetch import ROOT

    def run(st):
        t = time.time()
        log = ROOT / "data" / "work" / "US" / st / "build.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "GT_STATE": st, **({"GT_BUILT": built} if built else {})}
        with open(log, "w") as f:
            rc = subprocess.run([sys.executable, "-I", str(HERE / "build.py"), "--one", st], stdout=f, stderr=subprocess.STDOUT, env=env).returncode
        lines = log.read_text().splitlines()
        flags = [x.strip() for x in lines if "MISSING LAYER" in x or "NOT COVERED" in x]
        print(f"{st}: {'built' if rc == 0 else 'FAILED'} in {time.time() - t:.0f}s" + "".join("\n    " + x for x in flags) + ("" if rc == 0 else "\n    " + "\n    ".join(lines[-25:])), flush=True)
        return st, rc
    with cf.ThreadPoolExecutor(jobs) as ex:
        bad = [st for st, rc in ex.map(run, sts) if rc]
    print("ALL BUILT" if not bad else f"FAILED: {' '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
