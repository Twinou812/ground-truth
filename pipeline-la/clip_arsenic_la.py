"""Clip the USGS arsenic probability raster (Lombard 2021, BRT10_prob = chance a private well has > 10 ug/L)
to Louisiana parishes. Reads the national zip already in data/raw (no download). Run with .venv/bin/python -I."""
import sys, zipfile, rasterio, rasterio.mask, geopandas as gpd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import record_file, outdir, ROOT
from common import raw, ST_FIPS
zp, _ = raw("Map_Output_Data.zip")
co, _ = raw("cb_2024_us_county_500k")
st = gpd.read_file(f"zip://{co}"); st = st[st.STATEFP == ST_FIPS]
out = outdir("la_usgs_arsenic") / "louisiana_clip"; out.mkdir(exist_ok=True)
n = [n for n in zipfile.ZipFile(zp).namelist() if n.endswith("BRT10_prob.tif")][0]
with rasterio.open(f"zip+file://{zp}!{n}") as src:
    img, tr = rasterio.mask.mask(src, [st.to_crs(src.crs).union_all()], crop=True)
    meta = src.meta | dict(height=img.shape[1], width=img.shape[2], transform=tr, compress="deflate")
    dest = out / "BRT10_prob_LA.tif"
    with rasterio.open(dest, "w", **meta) as dst:
        dst.write(img)
    v = img[0][img[0] != src.nodata] if src.nodata is not None else img[0]
    print(n, img.shape, "min/max", float(v.min()), float(v.max()))
record_file("la_usgs_arsenic", "https://doi.org/10.5066/P90RBJXS", "derived: clip of BRT10_prob.tif to LA parishes (cb_2024)",
            dest, "USGS data release, CC0 / public domain (Lombard et al. 2021)", note="clipped to Louisiana from the national Map_Output_Data.zip already in data/raw")
