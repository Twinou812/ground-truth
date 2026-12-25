"""Shared paths and helpers for the Ground Truth pipeline, New Mexico. The helpers are Louisiana's (pipeline-la/common.py);
only the state settings and the tribal-system rule are different."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("gt_la_common", Path(__file__).resolve().parents[1] / "pipeline-la" / "common.py")
_la = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_la)

ST, ST_FIPS, ST_NAME = "NM", "35", "New Mexico"
_la.ST, _la.ST_FIPS, _la.ST_NAME = ST, ST_FIPS, ST_NAME
_la.WORK = _la.ROOT / "data" / "work" / ST
_la.OUT = _la.ROOT / "site-data" / ST
for _d in (_la.WORK, _la.OUT):
    _d.mkdir(parents=True, exist_ok=True)
globals().update({k: v for k, v in vars(_la).items() if not k.startswith("__") and k not in ("_spec",)})

# Who oversees a system, from the first two characters of its number. EPA gives systems on tribal land
# numbers that don't start with NM:
#   NM.......  New Mexico Environment Department
#   0635.....  EPA Region 6 (Pueblos, Jicarilla Apache Nation, Mescalero Apache Tribe)
#   NN35.....  Navajo Nation EPA
#   0935.....  EPA Region 9 (some Navajo communities and schools)
# In all three tribal forms characters 3-4 are 35, New Mexico's number. STATE_CODE can't be used: it is a mailing
# address, and the Navajo Tribal Utility Authority's systems say AZ.
OVERSEER = {"NM": "nmed", "06": "epa6", "NN": "nnepa", "09": "epa9"}


def in_state(pwsid):
    p = pwsid or ""
    return p[:2] == "NM" or (p[2:4] == ST_FIPS and p[:2] in ("06", "09", "NN"))


def is_tribal(pwsid):
    return in_state(pwsid) and pwsid[:2] != "NM"
