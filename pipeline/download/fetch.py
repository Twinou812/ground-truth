"""Download helper for Ground Truth raw data.

Saves to data/raw/<source>/<YYYY-MM-DD>/<filename> and appends a row to
data/raw/MANIFEST.csv (source, page_url, file_url, date_pulled, size_bytes,
sha256, license_note, status, note). Failures are recorded, not raised.
"""
import csv, datetime as dt, hashlib, os, sys, time
from pathlib import Path
import requests

# Project folder: the nearest parent that holds pipeline/ (works from scripts/ and from pipeline/download/).
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pipeline").is_dir())
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "MANIFEST.csv"
FIELDS = ["source", "page_url", "file_url", "date_pulled", "file_path",
          "size_bytes", "sha256", "license_note", "status", "note"]
UA = "ground-truth-data-pull/0.1 (public-interest research; python-requests)"
TODAY = dt.date.today().isoformat()


def _log(row):
    new = not MANIFEST.exists()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def outdir(source):
    d = RAW / source / TODAY
    d.mkdir(parents=True, exist_ok=True)
    return d


def record_file(source, page_url, file_url, path, license_note, note=""):
    """Log a file that was produced locally (e.g. a clip or API pull)."""
    path = Path(path)
    _log(dict(source=source, page_url=page_url, file_url=file_url,
              date_pulled=TODAY, file_path=str(path.relative_to(ROOT)),
              size_bytes=path.stat().st_size, sha256=sha256(path),
              license_note=license_note, status="ok", note=note))


def record_failure(source, page_url, file_url, license_note, note):
    _log(dict(source=source, page_url=page_url, file_url=file_url,
              date_pulled=TODAY, license_note=license_note,
              status="FAILED", note=note))


def fetch(source, page_url, file_url, license_note, filename=None,
          retries=4, timeout=(30, 300), params=None, note="", headers=None):
    filename = filename or file_url.split("?")[0].rstrip("/").split("/")[-1]
    dest = outdir(source) / filename
    part = dest.with_suffix(dest.suffix + ".part")
    last = None
    for attempt in range(1, retries + 1):
        try:
            with requests.get(file_url, params=params, stream=True,
                              timeout=timeout, headers=headers or {"User-Agent": UA}) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            os.replace(part, dest)
            record_file(source, page_url, file_url, dest, license_note, note)
            print(f"OK {source}: {dest.name} {dest.stat().st_size:,} bytes",
                  flush=True)
            return dest
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            print(f"retry {attempt}/{retries} {file_url}: {last}",
                  file=sys.stderr, flush=True)
            time.sleep(5 * attempt)
    if part.exists():
        part.unlink()
    record_failure(source, page_url, file_url, license_note, last)
    print(f"FAILED {source}: {file_url} ({last})", flush=True)
    return None
