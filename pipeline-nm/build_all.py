"""Run every New Mexico pipeline step in order: .venv/bin/python -I pipeline-nm/build_all.py
Ends with pipeline/check_violations.py NM; a non-zero exit from it (or any step) stops the build."""
import subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import geography, lands, water, wells, facilities, hazards, export_site, extras, publish, checks

for step in (geography, lands, water, wells, facilities, hazards, export_site, extras, publish, checks):
    t = time.time()
    print(f"== {step.__name__}", flush=True)
    step.main()
    print(f"   {time.time() - t:.0f}s", flush=True)

print("== add_by_town", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "add_by_town.py"), "NM"]).returncode
if rc:
    sys.exit(f"add_by_town failed for NM (exit {rc}): site-data/NM/site must not be published")

print("== check_violations", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "check_violations.py"), "NM"]).returncode
if rc:
    sys.exit(f"check_violations failed for NM (exit {rc}): site-data/NM/site must not be published")
