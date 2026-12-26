"""Run every Texas pipeline step in order: .venv/bin/python pipeline/build_all.py
Ends with check_violations.py; a non-zero exit from it (or any step) stops the build with a non-zero exit."""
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
rc = subprocess.run([sys.executable, "-I", str(HERE / "add_tribal.py"), "TX"]).returncode
if rc:
    sys.exit(f"add_tribal failed for TX (exit {rc}): site-data/TX/site must not be published")

print("== fix_maps", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE / "fix_maps.py"), "TX"]).returncode
if rc:
    sys.exit(f"fix_maps failed for TX (exit {rc}): site-data/TX/site must not be published")

print("== add_by_town", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE / "add_by_town.py"), "TX", "--names-only"]).returncode
if rc:
    sys.exit(f"add_by_town failed for TX (exit {rc}): site-data/TX/site must not be published")

print("== check_violations", flush=True)
rc = subprocess.run([sys.executable, "-I", str(HERE / "check_violations.py"), "TX"]).returncode
if rc:
    sys.exit(f"check_violations failed for TX (exit {rc}): site-data/TX/site must not be published")
