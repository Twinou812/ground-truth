"""Download helper, New Mexico: Louisiana's helper, saving to data/raw/NM/ instead."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("gt_la_fetch", Path(__file__).resolve().parents[1] / "pipeline-la" / "fetch.py")
_f = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_f)


def outdir(source):
    d = _f.RAW / "NM" / source / _f.TODAY
    d.mkdir(parents=True, exist_ok=True)
    return d


_f.outdir = outdir
fetch, record_file, record_failure, UA, ROOT, TODAY = _f.fetch, _f.record_file, _f.record_failure, _f.UA, _f.ROOT, _f.TODAY
