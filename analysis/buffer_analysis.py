import sys
from pathlib import Path
import rioxarray as rxr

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
for region_name, aggr_path in james_inputs.items():
    wgs84_pth = outdir / (region_name + "_WGS84.nc")

    da_wgs84 = f.load_netcdf_with_crs(aggr_path)
    if not wgs84_pth.exists():
        da_wgs84.to_netcdf(wgs84_pth)
