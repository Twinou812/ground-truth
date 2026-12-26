"""Run every Louisiana pipeline step in order: .venv/bin/python pipeline-la/build_all.py
Ends with pipeline/check_violations.py LA; a non-zero exit from it (or any step) stops the build with a non-zero exit."""
import subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import geography, water, wells, facilities, hazards, export_site, extras, publish, checks

for step in (geography, water, wells, facilities, hazards, export_site, extras, publish, checks):
    t = time.time()
    print(f"== {step.__name__}", flush=True)
    step.main()
    print(f"   {time.time() - t:.0f}s", flush=True)

print("== add_tribal", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "add_tribal.py"), "LA"]).returncode
if rc:
    sys.exit(f"add_tribal failed for LA (exit {rc}): site-data/LA/site must not be published")

print("== fix_maps", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "fix_maps.py"), "LA"]).returncode
if rc:
    sys.exit(f"fix_maps failed for LA (exit {rc}): site-data/LA/site must not be published")

print("== add_by_town", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "add_by_town.py"), "LA", "--names-only"]).returncode
if rc:
    sys.exit(f"add_by_town failed for LA (exit {rc}): site-data/LA/site must not be published")

print("== check_violations", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE.parent / "pipeline" / "check_violations.py"), "LA"]).returncode
if rc:
    sys.exit(f"check_violations failed for LA (exit {rc}): site-data/LA/site must not be published")
