#!/usr/bin/env python3
"""
Process pruned plume features to:
- locate each source plume GeoJSON (from PRUNED_PLUMES_PATH),
- read metadata.level3_product,
- build a gs:// path by replacing "[prod]" with "msat-prod-data-methanesat-level3",
- download the L3 NetCDF to ./l3 if missing,
- find the associated XCH4 Clumps GeoJSON (from SRC_DIR),
- mask the L3 xch4 by the clump geometry for the matching plume_id,
- write a GeoTIFF named: <basename(level3_product)>_<plume_id>.tif to CROPPED_TIF_DIR

Preparation:
- Download DI manually pruned GrowingBox and AssociatedXCH4Clumps files for targets of interest
    - i.e. /Volumes/metis/MSAT/l4_di/data/t55
    - use script /Volumes/metis/MSAT/l4_di/data/download_from_target.sh
- Merge the pruned plumes using nested script /Volumes/metis/MSAT/l4_di/data/t55/pruned/merge_target_here.sh

TODO:
- Run in cloud for every QAQC plume
"""

import json
import subprocess
from pathlib import Path

import geopandas as gpd
import rasterio
import rioxarray  # noqa: F401 (registers .rio)
import xarray as xr
from shapely.geometry import mapping

# ------------------------------
# CONFIG (edit paths if needed)
# ------------------------------
# target
t = "t55"
# t = "t92"
# t = "t53"

## Auto config
SRC_DIR = Path(f"/Volumes/metis/MSAT/l4_di/data/{t}")
L3_DIR = SRC_DIR / "l3"
CROPPED_TIF_DIR = L3_DIR / "cropped_plume"
PRUNED_PLUMES_PATH = SRC_DIR / f"pruned/{t}_pruned_merged.geojson"
CROPPED_TIF_DIR.mkdir(parents=True, exist_ok=True)


# ------------------------------
# HELPERS
# ------------------------------
def load_json(p: Path) -> dict:
    with p.open("r") as f:
        return json.load(f)


def gsutil_cp(gs_path: str, local_path: Path) -> None:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    if local_path.exists():
        return
    # Prefer gs:// prefix if missing
    if not gs_path.startswith("gs://"):
        gs_path = "gs://" + gs_path
    subprocess.run(["gsutil", "-m", "cp", gs_path, str(local_path)], check=True)


def level3_to_gs_path(level3_product: str) -> str:
    # Replace leading token "[prod]" with the bucket name (no leading gs:// here)
    # Example: "[prod]/regrid/t92/..." -> "msat-prod-data-methanesat-level3/regrid/t92/..."
    if not level3_product.startswith("[prod]/"):
        raise ValueError(f"Unexpected level3_product format: {level3_product}")
    return "msat-prod-data-methanesat-level3/" + level3_product[len("[prod]/") :]


def open_xch4_da(nc_path: Path):
    """
    Open xch4 from NetCDF in a way that preserves georeferencing for rioxarray.
    Tries rasterio subdataset first; falls back to xarray + rioxarray if needed.
    """
    # Try rasterio-style NETCDF VRT
    subds = f"NETCDF:{nc_path}:xch4"
    try:
        da = rioxarray.open_rasterio(subds)  # DataArray with .rio
        # Squeeze band dim if present (some L3s store as single-band)
        if "band" in da.dims and da.sizes["band"] == 1:
            da = da.isel(band=0, drop=True)
        return da
    except Exception:
        pass

    # Fallback: xarray, then ensure CRS/transform present
    ds = xr.open_dataset(nc_path)
    if "xch4" not in ds:
        raise KeyError(f"'xch4' not found in {nc_path}")
    da = ds["xch4"]
    # If georeferencing attrs are present, rioxarray will pick them up
    if not hasattr(da, "rio"):
        raise RuntimeError("rioxarray not available or failed to attach .rio")
    # If CRS missing, try reading with rasterio to fetch geotransform/CRS
    with rasterio.open(nc_path) as src:
        if src.crs:
            da = da.rio.write_crs(src.crs, inplace=True)
        if src.transform:
            da = da.rio.write_transform(src.transform, inplace=True)
    return da


def clip_by_geom(da, geom_gdf: gpd.GeoDataFrame):
    # Reproject clumps to match raster if needed
    # geom_gdf will typically be one Polygon
    if da.rio.crs is None:
        raise ValueError("Raster has no CRS; cannot safely clip.")
    clumps = geom_gdf.to_crs(da.rio.crs)
    geoms = [mapping(g) for g in clumps.geometry if g is not None]
    if not geoms:
        raise ValueError("No valid geometries to clip.")
    # clip() masks outside geometries; drop=True trims bounds
    return da.rio.clip(geoms, crs=clumps.crs, drop=True)


def src_plume_path(basename_no_ext: str) -> Path:
    # Source plume files are in "." with .geojson extension
    return SRC_DIR / "pruned" / f"{basename_no_ext}.geojson"


def clumps_path_from_file(basename_no_ext: str) -> Path:
    # Replace prefix
    repl = basename_no_ext.replace("MSAT_L4_GrowingBox_", "MSAT_L4_AssociatedXCH4Clumps_").replace(
        "_pruned", ""
    )
    return SRC_DIR / f"{repl}.geojson"


# ------------------------------
# MAIN
# ------------------------------
def main():
    pruned = load_json(PRUNED_PLUMES_PATH)
    features = pruned.get("features", [])
    if not features:
        raise SystemExit("No features found in pruned plumes file.")

    for feat in features:
        props = feat.get("properties", {})
        file_stub = props.get("file")  # e.g., MSAT_L4_GrowingBox_..._pruned (no .geojson)
        plume_id = props.get("plume_id")
        if not file_stub or plume_id is None:
            print("Skipping feature with missing 'file' or 'plume_id'")
            continue

        # 1) Read source plume GeoJSON from "."
        src_plume = src_plume_path(file_stub)
        if not src_plume.exists():
            raise FileNotFoundError(f"Missing source plume: {src_plume}")
        src_data = load_json(src_plume)

        # 2) Grab metadata.level3_product (and note product_path if needed)
        metadata = src_data.get("metadata", {})
        product_path = metadata.get("product_path")  # not used further, but captured per request
        level3_product = metadata.get("level3_product")
        if not level3_product:
            raise KeyError(f"'level3_product' missing in metadata of {src_plume}")

        # 3) Build gs:// path & download to ./l3 if missing
        gs_no_scheme = level3_to_gs_path(level3_product)  # bucket/path without gs://
        local_nc = L3_DIR / Path(level3_product).name
        if not local_nc.exists():
            gsutil_cp(f"gs://{gs_no_scheme}", local_nc)
            # print(f"Copied {gs_no_scheme}")
        else:
            # print(f"Local exists: {local_nc}")
            pass
        # 4) Find associated XCH4 Clumps GeoJSON and pick the geometry for this plume_id
        clumps_path = clumps_path_from_file(file_stub)
        if not clumps_path.exists():
            raise FileNotFoundError(f"Missing clumps file: {clumps_path}")
        clumps_gdf = gpd.read_file(clumps_path)
        # plume_id may be int in props; ensure we filter correctly
        clump_for_plume = clumps_gdf[clumps_gdf["plume_id"].astype(int) == int(plume_id)]
        if clump_for_plume.empty:
            raise ValueError(f"No clump geometry found for plume_id={plume_id} in {clumps_path}")

        # 5) Open xch4 & clip by clump geometry
        da = open_xch4_da(local_nc)
        da_clipped = clip_by_geom(da, clump_for_plume)

        # 6) Write GeoTIFF
        out_name = f"{Path(level3_product).stem}_{plume_id}"
        out_path = CROPPED_TIF_DIR / Path(out_name).with_suffix(".tif")
        # Ensure nodata is present
        nodata = da_clipped.rio.nodata
        if nodata is None:
            # choose a nodata that won't collide with valid xch4 (which is positive)
            da_clipped = da_clipped.rio.write_nodata(-9999.0, inplace=True)
        da_clipped.rio.to_raster(out_path, compress="DEFLATE")
        print(f"Wrote {out_path}  (src={local_nc.name}, plume_id={plume_id})")


if __name__ == "__main__":
    main()
