import sys
from pathlib import Path
import rioxarray as rxr
import xarray as xr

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

## Custom for James netcdfs, after my editing script
# for region_name, aggr_path in james_inputs.items():
#     wgs84_pth = outdir / (region_name + "_WGS84.nc")

#     da_wgs84 = f.load_netcdf_with_crs(aggr_path)
#     if not wgs84_pth.exists():
#         da_wgs84.to_netcdf(wgs84_pth)


##############################
# 1) Multiplpy by dissagregation fraction
##############################

cams = f.load_netcdf_with_crs(cams_path)
for wgs84_file in outdir.glob("*_WGS84.nc"):
    ong_frac_pth = str(wgs84_file).replace("_WGS84.nc", "_WGS84_ONG.nc")
    da = f.load_netcdf_with_crs(wgs84_file)
    da_mult = f.reproject_multiply(da, cams, ["flux", "flux_km2"], "ong_frac")
    da_mult.to_netcdf(ong_frac_pth)
pass
