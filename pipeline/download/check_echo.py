"""ECHO SDWA: Texas row counts, key columns, newest dates; write TX subsets to data/interim/echo_sdwa_TX/."""
import sys, zipfile, pandas as pd
from pathlib import Path
z = zipfile.ZipFile(sys.argv[1]); out = Path("data/interim/echo_sdwa_TX"); out.mkdir(parents=True, exist_ok=True)
for n in z.namelist():
    if not n.lower().endswith(".csv"): continue
    tx, total = [], 0
    for ch in pd.read_csv(z.open(n), dtype=str, chunksize=1_000_000, encoding="latin-1"):
        total += len(ch)
        tx.append(ch[ch.PWSID.str.startswith("TX", na=False)] if "PWSID" in ch else ch.iloc[0:0])
    t = pd.concat(tx)
    dates = {c: str(pd.to_datetime(t[c], errors="coerce", format="mixed").max())[:10] for c in t.columns
             if ("DATE" in c.upper() or c.upper().endswith("_DT")) and len(t)}
    print(f"\n{n}: national {total:,}  TX {len(t):,}")
    print("  cols:", list(t.columns))
    print("  newest:", {k: v for k, v in dates.items() if v != "NaT"})
    if len(t): t.to_csv(out / Path(n).name, index=False)
