"""Clip USGS arsenic probability rasters (Lombard 2021) to the Texas boundary."""
import sys, zipfile, rasterio, rasterio.mask, geopandas as gpd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import record_file, outdir
zp, counties = sys.argv[1], sys.argv[2]
tx = gpd.read_file(counties)
out = outdir("usgs_arsenic") / "texas_clip"; out.mkdir(exist_ok=True)
names = [n for n in zipfile.ZipFile(zp).namelist() if n.endswith(".tif")]
for n in names:
    with rasterio.open(f"zip+file://{zp}!{n}") as src:
        shape = tx.to_crs(src.crs).union_all()
        img, tr = rasterio.mask.mask(src, [shape], crop=True)
        meta = src.meta | dict(height=img.shape[1], width=img.shape[2], transform=tr, compress="deflate")
        dest = out / Path(n).name.replace(".tif", "_TX.tif")
        with rasterio.open(dest, "w", **meta) as dst:
            dst.write(img)
        v = img[0][img[0] != src.nodata] if src.nodata is not None else img[0]
        print(Path(n).name, src.crs.to_string()[:40], src.res, img.shape, "min/max", float(v.min()), float(v.max()))
    record_file("usgs_arsenic", "https://doi.org/10.5066/P90RBJXS", f"derived: clip of {Path(n).name} to TX counties (cb_2024)",
                dest, "USGS data release, CC0 / public domain (Lombard et al. 2021)", note="clipped to Texas")
