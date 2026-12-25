"""Step H: Louisiana's publishing rules (pipeline-la/publish.py), reading New Mexico's data center file for its date."""
import importlib.util
from pathlib import Path
from common import manifest

_spec = importlib.util.spec_from_file_location("gt_la_publish", Path(__file__).resolve().parents[1] / "pipeline-la" / "publish.py")
_p = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_p)
_p.osm_pulled = lambda: max((r["date_pulled"] for r in manifest() if "new_mexico_dc_osm.geojson" in r["file_path"]), default=None)
main = _p.main
