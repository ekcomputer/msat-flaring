import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rioxarray as rxr
import xarray as xr
from matplotlib import pyplot as plt
from rasterstats import zonal_stats

parent = str(Path.cwd().parent)
sys.path.insert(0, str(Path.cwd()))
import buffer_analysis_functions as f
from kludge_ong import kludge_ong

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

buffers = [1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32]  # km


## Derived
outdir_zstats_country = outdir / "zstats" / "country"
outdir_zstats_flares = outdir / "zstats" / "flares"
outdir_zstats_country.mkdir(parents=True, exist_ok=True)
outdir_zstats_flares.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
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

    # cams = f.load_netcdf_with_crs(cams_path)
    # for wgs84_file in outdir.glob("*_WGS84.nc"):
    #     ong_frac_pth = str(wgs84_file).replace("_WGS84.nc", "_WGS84_ONG.nc")
    #     da = f.load_netcdf_with_crs(wgs84_file)
    #     da_mult = f.reproject_multiply(da, cams, ["flux", "flux_km2"], "ong_frac", ["o_ong_frac"])
    #     da_mult.to_netcdf(ong_frac_pth)
    # pass

    # # TEMP
    # kludge_ong()

    ## Gdal:
    """
    gdalbuildvrt 3regions_flux.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux NETCDF:"Rub_al_khali_WGS84.nc":flux NETCDF:"Zagros_WGS84.nc":flux
    gdalbuildvrt 3regions_flux_km2.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux_km2 NETCDF:"Rub_al_khali_WGS84.nc":flux_km2 NETCDF:"Zagros_WGS84.nc":flux_km2

    gdalbuildvrt -b 1 3regions_ONG.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":flux NETCDF:"Rub_al_khali_WGS84_ONG.nc":flux NETCDF:"Zagros_WGS84_ONG.nc":flux
    gdalbuildvrt -b 1 3regions_O_ONG_f.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":o_ong_frac NETCDF:"Rub_al_khali_WGS84_ONG.nc":o_ong_frac NETCDF:"Zagros_WGS84_ONG.nc":o_ong_frac
    """

    ##############################
    # 3) Zonal stats: countries
    ##############################
    # rasters = {
    #     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_flux.vrt": "sum",
    #     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_ONG.vrt": "sum",
    #     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_O_ONG_f.vrt": "mean",
    # }
    # countries = f.load_countries(use_mask="minimal")
    # for raster_pth in rasters.keys():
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

    # pass

    # ## Now load each output csv and merge on NAME to make a summary. keep the stat indicated
    # # in `rasters` and replace with stem of file.

    # summary = None
    # for raster_pth, stat in rasters.items():
    #     outpath_csv = outdir_zstats_country / (Path(raster_pth).stem + "_by_country.csv")
    #     df = pd.read_csv(outpath_csv)
    #     df = df[["NAME", stat]].rename(columns={stat: Path(raster_pth).stem.replace("3regions_", "")})

    #     if summary is None:
    #         summary = df
    #     else:
    #         summary = summary.merge(df, on="NAME", how="outer")

    # # Compute ONG fraction as 3regions_ONG / 3regions_flux
    # summary["ONG_fraction"] = (summary["ONG"] / summary["flux"]).replace(
    #     [np.inf, -np.inf], np.nan
    # )
    # summary[["flux", "ONG"]] /= 1000

    # # Write out

    # summary.to_csv(outdir_zstats_country / "3regions_summary.csv")

    ##############################
    # 4) Prep outlines
    ##############################
    # raster = rxr.open_rasterio(
    #     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_flux.vrt"
    # )
    # gdf = f.valid_data_outline(raster)
    # pass
    # gdf.to_file(outdir / "3regions_outline.gpkg")

    ##############################
    # 5) Buffer analysis: by flare
    ##############################
    rasters = {
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_flux.vrt": [
            "sum",
            "count",
        ],
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_ONG.vrt": [
            "sum",
            "count",
        ],
        # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_O_ONG_f.vrt": "mean",
    }
    countries = f.load_countries(use_mask="minimal", bbox=(40, 17, 66, 34))
    viirs = f.load_viirs()
    mask = gpd.read_file(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/_geoprocessing/kuwait_landfill_mask.gpkg.shp"
    )
    # raster_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_flux.vrt"
    agg_map = f.agg_map.copy()
    agg_map.update({"sum": "sum", "count": "sum"})

    for raster_pth, stats in rasters.items():
        summary = None
        print(raster_pth)
        # outpath_csv = outdir_zstats_country / (Path(raster_pth).stem + "_by_country.csv")
        # df = pd.read_csv(outpath_csv)
        var = Path(raster_pth).stem.replace("3regions_", "")  # e.g. flux or ONG

        for buffer in buffers:
            gdf_buff = f.buffer_in_projection(
                viirs,
                f.equidistant_proj,
                buffer * 1000,
                None,  # mask,
                dissolve=True,
            )
            countriesXbuffers = gpd.overlay(
                countries.explode(ignore_index=True, index_parts=False),
                gdf_buff,
                how="intersection",
            )

            zs = zonal_stats(
                countriesXbuffers,
                raster_pth,
                stats=stats,
                nodata=None,
                geojson_out=False,
                raster_out=False,
            )
            merged = countriesXbuffers.join(pd.DataFrame(zs).dropna(), how="inner")
            merged["buffer"] = buffer
            df_summary = merged.groupby(["NAME", "buffer"], as_index=False).agg(agg_map)

            if summary is None:
                summary = df_summary
            else:
                summary = pd.concat([summary, df_summary], ignore_index=True)

        # output_col_names = {}
        rename_dict = {}
        for field, method in agg_map.items():
            col_name = f"{field.replace(' ', '_')}_{method}"
            # output_col_names[field] = col_name
            rename_dict[field] = col_name
        for stat in stats:
            rename_dict.update({stat: f"{var}_{stat}"})
            if stat is not "count":
                # units : t / hr
                summary[stat] /= 1000

        # normalize fluxes by area
        summary = summary.rename(columns=rename_dict)

        # Convert counts to areas using pixel_area_geographic
        count_col = f"{var}_count"
        area_col = f"{var}_area_km2"
        if count_col in summary.columns:
            da = rxr.open_rasterio(raster_pth)
            # uses approximation that all cells in the domain have the same area (WGS projection)
            # in reality, min area: 16.68, max: 18.59, mean: 17.71
            # Units: km2
            summary[area_col] = summary[count_col] * f.pixel_area_geographic(da).mean().data / 1e6

        # Create flux rate fields (flux per unit area)
        sum_col = f"{var}_sum"
        flux_rate_col = f"{var}_rate"
        if sum_col in summary.columns and area_col in summary.columns:
            # units : kg / hr / km2
            summary[flux_rate_col] = summary[sum_col] / summary[area_col] * 1e3
            # Handle division by zero
            summary[flux_rate_col] = summary[flux_rate_col].replace([np.inf, -np.inf], np.nan)

        summary.set_index(["NAME", "buffer"]).to_csv(outdir_zstats_flares / f"3regions_{var}.csv")

    pass
    # Load and merge all CSVs in outdir_zstats_flares
    summary_all = None

    # delete previous merged file versions
    (outdir_zstats_flares / "3regions_summary.csv").unlink(missing_ok=True)
    for csv_file in outdir_zstats_flares.glob("*.csv"):
        df = pd.read_csv(csv_file)
        if summary_all is None:
            summary_all = df
        else:
            summary_all = summary_all.merge(
                df, on=["NAME", "buffer"], how="outer", suffixes=("", "_dup")
            )

    # Remove duplicate columns
    summary_all = summary_all.loc[:, ~summary_all.columns.str.endswith("_dup")]
    summary_all.to_csv(outdir_zstats_flares / "3regions_summary.csv", index=False)

    ##############################
    # 6) Merge flares and countries zstats
    ##############################
