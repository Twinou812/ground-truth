"""Clip the national USGS arsenic probability raster already in data/raw to New Mexico (no download)."""
import sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rasterio, rasterio.mask, geopandas as gpd
from fetch import record_file, outdir
from common import raw, ST_FIPS

zp, _ = raw("Map_Output_Data.zip")
co, _ = raw("cb_2024_us_county_500k")
st = gpd.read_file(f"zip://{co}"); st = st[st.STATEFP == ST_FIPS]
n = [n for n in zipfile.ZipFile(zp).namelist() if n.endswith("BRT10_prob.tif")][0]
dest = outdir("nm_usgs_arsenic") / "BRT10_prob_NM.tif"
with rasterio.open(f"zip+file://{zp}!{n}") as src:
    img, tr = rasterio.mask.mask(src, [st.to_crs(src.crs).union_all()], crop=True)
    meta = src.meta | dict(height=img.shape[1], width=img.shape[2], transform=tr, compress="deflate")
    with rasterio.open(dest, "w", **meta) as dst:
        dst.write(img)
print(n, img.shape)
record_file("nm_usgs_arsenic", "https://doi.org/10.5066/P90RBJXS", "derived: clip of BRT10_prob.tif to New Mexico counties (cb_2024)",
            dest, "USGS data release, CC0 / public domain (Lombard et al. 2021)", note="clipped from the national Map_Output_Data.zip already in data/raw")
