"""The one health violation in Nevada's 2025 report that EPA's file has under another kind. Run last, after every rebuild:
  .venv/bin/python -B -I pipeline-nv/nv_state_reports.py <public/data>
Sunset MHP (NV0005066), nitrate, October to December 2025. The state: code 01, over the limit, 11 mg/L (Annual Compliance Report 2025, Appendix B,
PDF page 106, made June 29, 2026, read December 30, 2026). EPA's file of October 13, 2026: code 04, a missed repeat test, Resolved.
There is no "through": EPA's file has Nevada's newer limit violations, so this one isn't shown as running to today."""
import json, sys
from pathlib import Path
p = Path(sys.argv[1]) / "NV/water-systems.json"; j = json.loads(p.read_text())
r = next(r for r in j["rows"] if r["pwsid"] == "NV0005066")
if any(v["contaminant"] == "Nitrate" for v in r["violations_5y"]): r.pop("state_reports", None); print("EPA's file has it now: taken out")
else:
    r["state_reports"] = {"other_kind": True, "reports": [{"year": 2025, "url": "https://ndep.nv.gov/uploads/water-drinking-pws-docs/ACR_2025.pdf", "dated": "2026-06"}],
                          "violations": [{"contaminant": "Nitrate", "begin": "2025-10-01", "end": "2025-12-31", "lv": 11}]}
p.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")))
