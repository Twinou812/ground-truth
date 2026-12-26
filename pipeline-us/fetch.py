"""Downloads for every state, saved under data/raw/US/ with their own list, data/raw/US/MANIFEST.csv.

data/raw/MANIFEST.csv (the list the Texas, Louisiana and New Mexico builds share) is only read, so this can run beside any other job.
A file that is already here is never downloaded twice.
"""
import csv, datetime as dt, fcntl, hashlib, os, sys, time
from pathlib import Path
import requests

ROOT = Path(os.environ.get("GT_ROOT") or Path(__file__).resolve().parents[1])
RAW = ROOT / "data" / "raw"
SHARED = RAW / "MANIFEST.csv"
OWN = RAW / "US" / "MANIFEST.csv"
FIELDS = ["source", "page_url", "file_url", "date_pulled", "file_path", "size_bytes", "sha256", "license_note", "status", "note"]
UA = "ground-truth-data-pull/0.2 (public-interest research; python-requests)"
TODAY = dt.date.today().isoformat()


def rows():
    out = []
    for p in (SHARED, OWN):
        if p.exists():
            with open(p, newline="") as f:
                out += [r for r in csv.DictReader(f) if r["status"] == "ok"]
    return out


def find(name_part, source=None):
    """The newest file on this machine whose path holds name_part, or None."""
    hits = [r for r in rows() if name_part in r["file_path"] and (source is None or r["source"] == source) and (ROOT / r["file_path"]).exists()]
    return max(hits, key=lambda r: r["date_pulled"], default=None)


def _log(row):
    OWN.parent.mkdir(parents=True, exist_ok=True)
    with open(OWN, "a", newline="") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        w = csv.DictWriter(f, fieldnames=FIELDS)
        f.seek(0, 2)
        if f.tell() == 0:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def outdir(source, st="_national"):
    d = RAW / "US" / st / source
    d.mkdir(parents=True, exist_ok=True)
    return d


def record_file(source, page_url, file_url, path, license_note, note=""):
    path = Path(path)
    _log(dict(source=source, page_url=page_url, file_url=file_url, date_pulled=TODAY, file_path=str(path.relative_to(ROOT)),
              size_bytes=path.stat().st_size, sha256=sha256(path), license_note=license_note, status="ok", note=note))


def record_failure(source, page_url, file_url, license_note, note):
    _log(dict(source=source, page_url=page_url, file_url=file_url, date_pulled=TODAY, license_note=license_note, status="FAILED", note=str(note)[:500]))


def fetch(source, page_url, file_url, license_note, st="_national", filename=None, retries=4, timeout=(30, 300), params=None, note="", check=None):
    """One file. check(path) may raise if what came back isn't what was asked for (an error page saved as a zip, say)."""
    filename = filename or file_url.split("?")[0].rstrip("/").split("/")[-1]
    dest = outdir(source, st) / filename
    part = dest.with_suffix(dest.suffix + ".part")
    last = None
    for attempt in range(1, retries + 1):
        try:
            with requests.get(file_url, params=params, stream=True, timeout=timeout, headers={"User-Agent": UA}) as r:
                if r.status_code in (400, 404):      # asking again won't change it
                    last = f"HTTP {r.status_code}"
                    break
                r.raise_for_status()
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            if check:
                check(part)
            os.replace(part, dest)
            record_file(source, page_url, r.url, dest, license_note, note)
            print(f"OK {st} {source}: {dest.name} {dest.stat().st_size:,} bytes", flush=True)
            return dest
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            print(f"retry {attempt}/{retries} {st} {file_url[:120]}: {last[:200]}", file=sys.stderr, flush=True)
            time.sleep(10 * attempt)
    if part.exists():
        part.unlink()
    record_failure(source, page_url, file_url, license_note, last)
    print(f"FAILED {st} {source}: {file_url[:160]} ({str(last)[:200]})", flush=True)
    return None
