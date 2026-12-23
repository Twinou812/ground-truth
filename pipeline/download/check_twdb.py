"""TWDB GWDB: arsenic/fluoride/sulfate/nitrate coverage, joined to well locations."""
import sys, zipfile, pandas as pd
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]
rd = lambda n, **k: pd.read_csv(z.open(f"GWDBDownload/{n}"), sep="|", dtype=str, encoding="latin-1", on_bad_lines="warn", **k)
wells = rd("WellMain.txt", usecols=["StateWellNumber", "County", "Aquifer", "LatitudeDD", "LongitudeDD", "WellUse", "WellDepth"])
print("WellMain wells:", len(wells), "with lat/long:", wells.LatitudeDD.notna().sum())
pat = r"ARSENIC|FLUORIDE|SULFATE|NITRATE"
parts = []
for f in ["WaterQualityMajor.txt", "WaterQualityMinor.txt", "WaterQualityOtherUnassigned.txt", "WaterQualityCombination.txt"]:
    n = 0
    for ch in rd(f, chunksize=500_000, usecols=["StateWellNumber", "Aquifer", "SampleDate", "SampleYear", "ParameterCode",
                                              "ParameterDescription", "ParameterUnitOfMeasure", "ParameterFlag", "ParameterValue", "Reliability"]):
        n += len(ch)
        parts.append(ch[ch.ParameterDescription.str.contains(pat, case=False, na=False)].assign(src=f))
    print(f, "rows:", n)
wq = pd.concat(parts)
wq["analyte"] = wq.ParameterDescription.str.upper().str.extract(r"(ARSENIC|FLUORIDE|SULFATE|NITRATE)")[0]
print("\nParameter codes seen:")
print(wq.groupby(["analyte", "ParameterCode", "ParameterDescription", "ParameterUnitOfMeasure"], dropna=False).size().to_string())
wq = wq.merge(wells[["StateWellNumber", "LatitudeDD", "LongitudeDD", "WellUse"]], on="StateWellNumber", how="left")
wq["SampleDate"] = pd.to_datetime(wq.SampleDate, errors="coerce")
s = wq.groupby("analyte").agg(results=("ParameterValue", "size"), wells=("StateWellNumber", "nunique"),
                               with_latlon=("LatitudeDD", lambda x: x.notna().mean()),
                               with_aquifer=("Aquifer", lambda x: x.notna().mean()),
                               with_date=("SampleDate", lambda x: x.notna().mean()),
                               first=("SampleDate", "min"), newest=("SampleDate", "max"),
                               since_2015=("SampleDate", lambda x: (x >= "2015-01-01").sum()))
print("\n", s.to_string())
wq.to_csv(out, index=False)
print("saved", out, len(wq))
