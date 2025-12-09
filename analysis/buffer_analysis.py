import sys
from pathlib import Path
import rioxarray as rxr
import xarray as xr
from rasterstats import zonal_stats
import geopandas as gpd
import pandas as pd
import numpy as np

parent = str(Path.cwd().parent)
sys.path.insert(0, str(Path.cwd()))
import buffer_analysis_functions as f

"""Compute zonal stats on MSAT emissions based on countries and buffers around flares"""

# I/O
outdir = Path("/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted")
inputs = {
    "Saudi_ghawar": Path(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/comb_281_50_9_51/mean/mean_4km.tif"
    ),
    "Rub_al_khali": Path(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/comb_UAE_Oman_8_48_46_47/mean/mean_4km.tif"
    ),
}
james_inputs = {
    "Zagros": Path(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/zagros_area_weighted_flux_053_055_092_20251126.nc"
    )
}

# with my reprojection and ONG fraction
cams_path = Path(
    "/Volumes/metis/Datasets/CAMS/James_williams/edk_out/CAMS-GLOB-ANT_Glb_0.1x0.1_anthro_ch4_v6.2_yearly_2024_rates_only.nc"
)

buffers = [1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32]


## Derived
outdir_zstats_country = outdir / "zstats" / "country"
outdir_zstats_flares = outdir / "zstats" / "flares"
outdir_zstats_country.mkdir(parents=True, exist_ok=True)
outdir_zstats_flares.mkdir(parents=True, exist_ok=True)

##############################
# 1) Convert my aggs to WGS84 to mimic James
##############################

# for region_name, aggr_path in inputs.items():
#     wgs84_pth = outdir / (region_name + "_WGS84.nc")
#     da = rxr.open_rasterio(aggr_path)
#     da = da.where(da < 1e39)
#     da_wgs84 = f.reproject_fluxes(da, 0.04)

#     # write out
#     if not wgs84_pth.exists():
#         da_wgs84.to_netcdf(wgs84_pth)
# pass

# ## Custom for James netcdfs, after my editing script
# for region_name, aggr_path in james_inputs.items():
#     wgs84_pth = outdir / (region_name + "_WGS84.nc")

#     da_wgs84 = f.load_netcdf_with_crs(aggr_path)
#     if not wgs84_pth.exists():
#         da_wgs84 = da_wgs84.astype(np.float64)
#         da_wgs84 = da_wgs84[["flux", "flux_km2", "area_km2"]]
#         da_wgs84 = da_wgs84.rio.write_crs("EPSG:4326")
#         da_wgs84.to_netcdf(wgs84_pth)


##############################
# 2) Multiplpy by dissagregation fraction
##############################

cams = f.load_netcdf_with_crs(cams_path)
for wgs84_file in outdir.glob("*_WGS84.nc"):
    ong_frac_pth = str(wgs84_file).replace("_WGS84.nc", "_WGS84_ONG.nc")
    da = f.load_netcdf_with_crs(wgs84_file)
    da_mult = f.reproject_multiply(da, cams, ["flux", "flux_km2"], "ong_frac", ["o_ong_frac"])
    da_mult.to_netcdf(ong_frac_pth)
pass

## Gdal:
"""
gdalbuildvrt 3regions_flux.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux NETCDF:"Rub_al_khali_WGS84.nc":flux NETCDF:"Zagros_WGS84.nc":flux
gdalbuildvrt 3regions_flux_km2.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux_km2 NETCDF:"Rub_al_khali_WGS84.nc":flux_km2 NETCDF:"Zagros_WGS84.nc":flux_km2

gdalbuildvrt -b 1 3regions_ONG.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":flux NETCDF:"Rub_al_khali_WGS84_ONG.nc":flux NETCDF:"Zagros_WGS84_ONG.nc":flux
gdalbuildvrt -b 1 3regions_O_ONG_f.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":o_ong_frac NETCDF:"Rub_al_khali_WGS84_ONG.nc":o_ong_frac NETCDF:"Zagros_WGS84_ONG.nc":o_ong_frac
"""

##############################
# 3) Prep outlines
##############################


##############################
# 3) Buffer analysis
##############################
# rasters = [
#     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_flux.vrt",
#     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_ONG.vrt",
# ]
# countries = f.load_countries(use_mask="minimal")
# for raster_pth in rasters:
#     raster = rxr.open_rasterio(raster_pth)
#     zs = zonal_stats(
#         countries,
#         raster_pth,
#         stats=["mean", "sum", "count"],
#         nodata=None,
#         geojson_out=False,
#         raster_out=False,
#     )
#     gdf_out = countries.join(pd.DataFrame(zs).dropna(), how="inner")

#     # write out to outdir_zstats_country
#     outpath = outdir_zstats_country / (Path(raster_pth).stem + "_by_country.gpkg")
#     gdf_out.to_file(outpath, driver="GPKG")

#     # write out as csv
#     outpath_csv = outdir_zstats_country / (Path(raster_pth).stem + "_by_country.csv")
#     gdf_out.drop(columns="geometry").to_csv(outpath_csv, index=False)

pass
