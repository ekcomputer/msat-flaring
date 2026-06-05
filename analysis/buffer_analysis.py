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
import shutil

import buffer_analysis_functions as f
from kludge_ong import kludge_ong

"""Compute zonal stats on MSAT emissions based on countries and buffers around flares"""

# I/O
outdir = Path("/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3")

COUNTRY_MASK = "plume"
region = "country"  # "country" or "field"

james_inputs = {
    "Zagros": {
        "total": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/ZAGROS_053_055_092_area_weighted_flux.nc"
        ),
        "ONG": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/ZAGROS_053_055_092_area_weighted_flux_INT_MethaneSAT_ONG.nc"
        ),
    },
    "Saudi_ghawar": {
        "total": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/SAUDI_009_050_051_area_weighted_flux.nc"
        ),
        "ONG": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/SAUDI_009_050_051_area_weighted_flux_INT_MethaneSAT_ONG.nc"
        ),
    },
    "Rub_al_khali": {
        "total": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/UAE_008_046_047_048_area_weighted_flux.nc"
        ),
        "ONG": Path(
            "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/UAE_008_046_047_048_area_weighted_flux_INT_MethaneSAT_ONG.nc"
        ),
    },
}

# with my reprojection and ONG fraction
cams_path = Path(
    "/Volumes/metis/Datasets/CAMS/James_williams/edk_out/CAMS-GLOB-ANT_Glb_0.1x0.1_anthro_ch4_v6.2_yearly_2024_rates_only.nc"
)

buffers = [1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32]  # km


## Derived
if region == "country":
    outdir_zstats_region = outdir / "zstats" / "country"
    outdir_zstats_flares = outdir / "zstats" / "flares"
    region_var = "NAME"
elif region == "field":
    outdir_zstats_region = outdir / "zstats" / "field"
    outdir_zstats_flares = outdir / "zstats" / "fieldxflares"
    region_var = "OGIM_ID"
else:
    raise ValueError("Invalid region specified")

outdir_zstats_region.mkdir(parents=True, exist_ok=True)
outdir_zstats_flares.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    ##############################
    # 1) Copy files to working dir
    ##############################

    for region_name, paths_dict in james_inputs.items():
        total_wgs84_pth = outdir / (region_name + "_WGS84.nc")
        ong_wgs84_pth = outdir / (region_name + "_WGS84_ONG.nc")

        for key, path in paths_dict.items():
            if key == "total":
                wgs84_pth = total_wgs84_pth
            elif key == "ONG":
                wgs84_pth = ong_wgs84_pth
            if not wgs84_pth.exists():
                shutil.copy2(path, wgs84_pth)

    ## Gdal:
    """
    cd /Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3
    gdalbuildvrt 3regions_flux.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux NETCDF:"Rub_al_khali_WGS84.nc":flux NETCDF:"Zagros_WGS84.nc":flux
    gdalbuildvrt 3regions_flux_upper.vrt NETCDF:"Saudi_ghawar_WGS84.nc":upper_flux NETCDF:"Rub_al_khali_WGS84.nc":upper_flux NETCDF:"Zagros_WGS84.nc":upper_flux
    gdalbuildvrt 3regions_flux_lower.vrt NETCDF:"Saudi_ghawar_WGS84.nc":lower_flux NETCDF:"Rub_al_khali_WGS84.nc":lower_flux NETCDF:"Zagros_WGS84.nc":lower_flux
    gdalbuildvrt 3regions_flux_km2.vrt NETCDF:"Saudi_ghawar_WGS84.nc":flux_km2 NETCDF:"Rub_al_khali_WGS84.nc":flux_km2 NETCDF:"Zagros_WGS84.nc":flux_km2

    gdalbuildvrt -b 1 3regions_ONG.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":MethaneSAT_ONG NETCDF:"Rub_al_khali_WGS84_ONG.nc":MethaneSAT_ONG NETCDF:"Zagros_WGS84_ONG.nc":MethaneSAT_ONG
    # gdalbuildvrt -b 1 3regions_O_ONG_f.vrt NETCDF:"Saudi_ghawar_WGS84_ONG.nc":o_ong_frac NETCDF:"Rub_al_khali_WGS84_ONG.nc":o_ong_frac NETCDF:"Zagros_WGS84_ONG.nc":o_ong_frac
    """

    ##############################
    # 3) Zonal stats: countries
    ##############################
    rasters = {
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_flux.vrt": "sum",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_ONG.vrt": "sum",
        # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/3regions_O_ONG_f.vrt": "mean",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_flux_lower.vrt": "sum",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_flux_upper.vrt": "sum",
    }
    if region == "country":
        regions = f.load_countries(use_mask=COUNTRY_MASK)
    elif region == "field":
        regions = f.load_tesselated_oilfields()

    for raster_pth in rasters.keys():
        raster = rxr.open_rasterio(raster_pth)
        zs = zonal_stats(
            regions,
            raster_pth,
            stats=["mean", "sum", "count"],
            nodata=None,
            geojson_out=False,
            raster_out=False,
            all_touched=False,  # false by default
        )
        gdf_out = regions.join(pd.DataFrame(zs).dropna(), how="inner")

        # write out to outdir_zstats_country
        outpath = outdir_zstats_region / (Path(raster_pth).stem + "_by_country.gpkg")
        gdf_out.to_file(outpath, driver="GPKG")

        # write out as csv
        outpath_csv = outdir_zstats_region / (Path(raster_pth).stem + "_by_country.csv")
        gdf_out.drop(columns="geometry").to_csv(outpath_csv, index=False)

    # Now, as a workaround for uncertainty estimate on ONG data:
    # compute ONG: total flex ratio, and multiply it by both low and high uncertainty estimates
    # Note: this is invalid, because it assumes it is probable all cells can hit the lower high uncertainty limit at once
    ong = rxr.open_rasterio(list(rasters.keys())[1])
    flux = rxr.open_rasterio(list(rasters.keys())[0])
    flux_lower = rxr.open_rasterio(list(rasters.keys())[2])
    flux_upper = rxr.open_rasterio(list(rasters.keys())[3])

    ong_ratio = ong / flux
    ong_lower = ong_ratio * flux_lower
    ong_upper = ong_ratio * flux_upper

    ong_lower.name = "ONG_lower"
    ong_upper.name = "ONG_upper"

    ong_lower.rio.to_raster(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_ONG_lower.tif"
    )
    ong_upper.to_netcdf(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/3regions_ONG_upper.nc"
    )

    ## Now load each output csv and merge on NAME to make a summary. keep the stat indicated
    # in `rasters` and replace with stem of file.

    summary = None
    for raster_pth, stat in rasters.items():
        outpath_csv = outdir_zstats_region / (Path(raster_pth).stem + "_by_country.csv")
        df = pd.read_csv(outpath_csv)
        df = df[[region_var, stat]].rename(
            columns={stat: Path(raster_pth).stem.replace("3regions_", "")}
        )

        if summary is None:
            summary = df
        else:
            summary = summary.merge(df, on=region_var, how="outer")

    # Compute ONG fraction as 3regions_ONG / 3regions_flux
    # summary["ONG_fraction"] = (summary["ONG"] / summary["flux"]).replace([np.inf, -np.inf], np.nan)
    # Convert from kg / hr to t / hr
    summary[["flux", "ONG"]] /= 1000

    # Write out

    summary.to_csv(outdir_zstats_region / "3regions_summary.csv")

    ##############################
    # 4) Prep outlines
    ##############################
    raster = rxr.open_rasterio(
        # outdir / "3regions_flux.vrt"
        outdir
        / "3regions_ONG.vrt"
    )
    gdf_countryxobservations = f.valid_data_outline(raster)  # actually country outline x obs
    # gdf_countryxobservations.to_file(outdir / "3regions_outline.gpkg")

    ##############################
    # 5) Buffer analysis: by flare
    ##############################
    rasters = {
        outdir
        / "3regions_flux.vrt": [
            "sum",
            "count",
        ],
        outdir
        / "3regions_ONG.vrt": [
            "sum",
            "count",
        ],
        # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_O_ONG_f.vrt": "mean",
    }
    if region == "country":
        regions = f.load_countries(use_mask=COUNTRY_MASK)  # , bbox=(40, 17, 66, 34))
    elif region == "field":
        regions = f.load_tesselated_oilfields()
    viirs = f.load_viirs()

    agg_map = f.agg_map.copy()
    agg_map.update({"sum": "sum", "count": "sum", "area_buffer_km2": "sum"})
    del agg_map["BCM 2024"]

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
                distance=buffer * 1000,
                mask=None,  # mask,
                dissolve=True,
            )
            countriesXbuffers = gpd.overlay(
                regions.explode(ignore_index=True, index_parts=False),
                gdf_buff,
                how="intersection",
            )

            # After overlay, this stat is meaningless
            del countriesXbuffers["BCM 2024"]

            zs = zonal_stats(
                countriesXbuffers,
                raster_pth,
                stats=stats,
                nodata=None,
                geojson_out=False,
                raster_out=False,
                all_touched=False,  # false by default
            )

            merged = countriesXbuffers.join(pd.DataFrame(zs).dropna(), how="inner")
            merged["buffer"] = buffer
            merged["area_buffer_km2"] = (
                merged.clip(gdf_countryxobservations).to_crs(f.equal_area_proj).area / 1e6
            )
            df_summary = merged.groupby([region_var, "buffer"], as_index=False).agg(agg_map)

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
            if stat != "count":
                # units : t / hr
                summary[stat] /= 1000

        # normalize fluxes by area
        summary = summary.rename(columns=rename_dict)

        # Create flux rate fields (flux per unit area)
        sum_col = f"{var}_sum"
        flux_rate_col = f"{var}_rate"
        if sum_col in summary.columns:
            # units : kg / hr / km2
            summary[flux_rate_col] = summary[sum_col] / summary["area_buffer_km2_sum"] * 1e3
            # Handle division by zero
            summary[flux_rate_col] = summary[flux_rate_col].replace([np.inf, -np.inf], np.nan)

        summary.set_index([region_var, "buffer"]).to_csv(
            outdir_zstats_flares / f"3regions_{var}.csv"
        )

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
                df, on=[region_var, "buffer"], how="outer", suffixes=("", "_dup")
            )

    # Remove duplicate columns
    summary_all = summary_all.loc[:, ~summary_all.columns.str.endswith("_dup")]
    summary_all.to_csv(outdir_zstats_flares / "3regions_summary.csv", index=False)

    ##############################
    # 6) Merge flares and countries zstats
    ##############################

print("DONE.")
