import re
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from units import bcm2mt, kbd2ej, kboe2gj, kboe2mcm, kg_hr2mt_yr

# by country (x msat obs)
viirs_countryxobs_ts_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/edk_out/VIIRS_countryxobs_12_24.csv"
viirs_country_ts_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/edk_out/VIIRS_country_12_24.csv"
viirs_default_country_ts_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/edk_out/VIIRS_country_default_12_24.csv"

# by oilfield, from load_viirs_country_time_series()
viirs_field_ts_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/edk_out/VIIRS_field_12_24.csv"
viirs_field_observed_ts_pth = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/edk_out/VIIRS_field_observed_12_24.csv"

analysis_dir = Path("/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3")

# output tables
output_table_dir = Path(
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3/zstats/output_tables"
)


def load_flares_by_country(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country_3regions.csv",
):
    """MSAT obs only"""
    return (
        pd.read_csv(pth, index_col="NAME")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )


def load_flares_by_field(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_field.csv",
):
    """MSAT obs only"""
    # Drop fields with no mapped flares
    gdf = (
        pd.read_csv(pth, index_col="OGIM_ID")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )
    gdf_fields = load_ogim_fields().set_index("OGIM_ID")[["NAME"]]
    gdf = gdf.merge(gdf_fields, left_index=True, right_index=True, how="left")
    gdf.loc[2014305, "NAME"] = (
        "ABTEYMOUR"  # name left out from OGIM (https://www.gem.wiki/Abteymour_Oil_Field_(Iran))
    )
    # see further QAQC in analysis/plot_plumes_vs_fieldsxflares_scripted.ipynb
    return gdf


def load_flares_by_complete_country(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country.csv",
):
    """Loads dataset of VIIRS flares summed by country, globally, onshore only"""
    return (
        pd.read_csv(pth, index_col="NAME")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )


def load_countries(
    pth="/Volumes/thebe/Other/GIS_data/Natural_Earth/packages/Natural_Earth_quick_start/10m_cultural/ne_10m_admin_0_countries.shp",
    countries=None,
):
    """Loads country boundaries, with optional filtering to specific countries"""
    gdf = gpd.read_file(pth)
    if countries is not None:
        gdf = gdf[gdf["NAME"].isin(countries)]
    return gdf


def load_outline(
    pth=analysis_dir / "3regions_outline.gpkg",
):
    """represents the outline of observations, prior to intersecting with countries"""
    gdf = gpd.read_file(pth)
    return gdf


def load_outline_x_countries(
    pth=analysis_dir / "3regions_outline_intersect_countries.gpkg",
    countries=["Iran", "Iraq", "Kuwait", "Oman", "Saudi Arabia", "United Arab Emirates"],
):
    """represents the outline of observations, after intersecting with countries"""
    gdf = gpd.read_file(pth)
    gdf = gdf[gdf["NAME"].isin(countries)]
    return gdf


def load_ogim_fields(
    pth="/Volumes/metis/Datasets/EDF_OGIM/OGIM_v2.7.gpkg",
    layer="Oil_and_Natural_Gas_Fields",
    observed_only=False,
):
    gdf = gpd.read_file(pth, layer=layer)
    gdf.query(
        "OGIM_ID != 2014447", inplace=True
    )  # drop duplicated overlapping field JABAL FAUQI (others exist in Gulf countries TBD)
    if observed_only == True:
        mask = load_outline()
        gdf = gpd.clip(gdf, mask)
    return gdf


def load_viirs_24(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    observed_region=False,
):
    """Loads VIIRS flares dataset for 2024, with optional boundary masking to observed region"""
    if observed_region == True:
        mask = load_outline()
    else:
        mask = None
    df = gpd.read_file(pth, mask=mask)
    return df


def load_viirs_24_matching(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Lulu/edk_out/unep_2kmflare_nearest.gpkg",
    sector="Oil and Gas",
    observed_region=True,
):
    """2 km search radius, joined to nearest flare"""
    if observed_region == True:
        mask = load_outline()
    else:
        mask = None
    gdf = gpd.read_file(pth, driver="pyogrio", mask=mask)[
        [
            "ch4_fluxra",
            "ch4_flux_1",
            "Detection freq. 2024",
            "Avg temp., K",
            "id_plume",
            "satellite",
            "tile_date",
            "sector",
            "IDMYC",
            "BCM 2024",
            "distance",
        ]
    ]  # ch4_flux_1 = ch4_fluxrate_std
    gdf.rename(columns={"ch4_fluxra": "flux"}, inplace=True)
    gdf = gdf[gdf["sector"] == sector]
    gdf["flux_lo"] = gdf["flux"] - gdf["ch4_flux_1"]
    gdf["flux_hi"] = gdf["flux"] + gdf["ch4_flux_1"]
    gdf["satellite"] = (
        gdf["satellite"].str.split(" ").str[0].replace("Sentinel-5P/TROPOMI", "TROPOMI")
    )  # remove additional words
    gdf["datetime"] = pd.to_datetime(gdf["tile_date"])
    gdf = gdf.drop(columns=["tile_date"])
    return gdf


def load_viirs_jn_msat_flares(pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b1km_jn_msat_flare.gpkg"):
    gdf = gpd.read_file(pth)
    gdf["cloud_status"] = "clear"
    gdf["detection_type"] = "detection"
    return gdf


def _clean_viirs_columns(df):
    """Rename VIIRS dataframe columns to consistent naming convention"""
    rename_map = {
        "Avg_Temp_K": "Avg_temp.,_K_mean",
        "Clear_obs_2012": "Clear_obs_2012",
        "Clear_obs_2013": "Clear_obs_2013",
        "Clear_obs_2014": "Clear_obs_2014",
        "Detection freq. 2023": "Detection frequency 2023",
        "Detection freq. 2024": "Detection frequency 2024",
        "Avg. temp": "Avg. temp., K",
        "Avg temp., K": "Avg. temp., K",
        "Avg_Temp_K": "Avg. temp., K",
        "BCM 2017": "BCM_2017",
        "Detection freq.": "Detection_frequency",
        "FlareCount": "Flare count",
    }
    df = df.rename(columns=rename_map)
    df.columns = (
        df.columns.str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "_")
    )
    return df.rename(columns=rename_map)


def _load_viirs_time_series_2012_2016(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx",
    sheet_name="flares_upstream",
    multiplier=0.01,
):
    """Loads, clips, and concatenates VIIRS flares datasets from 2012-2016
    Same temp for each year, so no need to melt that column
    """
    df = pd.read_excel(pth, sheet_name=sheet_name)
    detection_freq_cols = [col for col in df.columns if col.startswith("Detection_frequency_")]
    for col in detection_freq_cols:
        df[col] = df[col] * multiplier
    df = _clean_viirs_columns(df)

    df_bcm = df.melt(
        id_vars=["id_key", "Latitude", "Longitude", "Avg_temp_K"],
        value_vars=[col for col in df.columns if col.startswith("BCM_")],
        var_name="year",
        value_name="BCM",
    )
    df_bcm["year"] = df_bcm["year"].str.replace("BCM_", "")
    df_freq = df.melt(
        id_vars=["id_key"],
        value_vars=detection_freq_cols,
        var_name="year",
        value_name="Detection_frequency",
    )
    df_freq["year"] = df_freq["year"].str.replace("Detection_frequency_", "")

    return pd.merge(df_bcm, df_freq, on=["id_key", "year"])


def _load_viirs_2017_plus(path, sheet_name, multiplier):
    """Load and clean VIIRS data from 2017 onwards"""
    df = pd.read_excel(path, sheet_name=sheet_name)
    df = _clean_viirs_columns(df)

    # Extract year from columns and save to new field
    df["year"] = (
        df.columns[df.columns.str.contains("BCM")][0].split("_")[1]
        if any(df.columns.str.contains("BCM"))
        else None
    )
    df.columns = df.columns.str.replace(r"_\d{4}$", "", regex=True)
    df["Detection_frequency"] = df["Detection_frequency"] * multiplier
    return df


def load_viirs_country_time_series(
    countries=["Iran", "Iraq", "Kuwait", "Oman", "Saudi Arabia", "United Arab Emirates"],
    aggregation="country",
    observed_only=True,
):
    """
    Loads, clips, aggregates by country, and concatenates VIIRS flares datasets from 2012-2024

    TODO: load upstream and downstream separately
    """
    files = {
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx": {
            "sheet": None,
            "multiplier": None,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2017_web_v1.xlsx": {
            "sheet": "flares_upstream",
            "multiplier": 1,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2018_web.xlsx": {
            "sheet": "flares upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2019_web_v20201114.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2020_web_v1.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2021_web.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2022_v20230526_web.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 1,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2023_v20230614_web_IDmatch.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 1,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.xlsx": {
            "sheet": "flare upstream",
            "multiplier": 1,
        },
    }
    if aggregation == "country":
        if observed_only:
            df_countries = load_outline_x_countries(countries=countries)
        else:
            df_countries = load_countries(countries=countries)
    elif aggregation == "field":
        df_countries = load_ogim_fields(observed_only=observed_only).to_crs("EPSG:4326")
    else:
        raise ValueError("aggregation must be one of 'country', or 'field'")
    dfs = []

    # All years in loop, 2012-2016 special treatment
    for pth, sheet_info in files.items():
        if (
            pth
            == "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx"
        ):
            df = _load_viirs_time_series_2012_2016()
        else:
            df = _load_viirs_2017_plus(pth, sheet_info["sheet"], sheet_info["multiplier"])

        df = gpd.GeoDataFrame(
            df, geometry=gpd.points_from_xy(df.Longitude, df.Latitude), crs="EPSG:4326"
        )
        if aggregation == "field":
            df = gpd.sjoin_nearest(df, df_countries, how="inner", max_distance=0.1)
            grouping_col = "OGIM_ID"
        else:
            df = gpd.sjoin(df, df_countries, how="inner", predicate="within")
            grouping_col = "NAME"
        df = df.drop(columns=[col for col in df.columns if col.startswith("index_")])

        # Aggregate by country
        agg_map = {
            "Detection_frequency": "mean",
            "BCM": "sum",
            "Avg_temp_K": "mean",
            "Latitude": "count",  # from VIIRS, just use to count within aggregation boundary
            "COUNTRY": "first",  # from OGIM
            "NAME": "first",  # from OGIM
        }
        agg_cols = {col: agg_map[col] for col in agg_map if col in df.columns}
        df_agg = df.groupby([grouping_col, "year"]).agg(agg_cols).reset_index()
        dfs.append(df_agg)

    # Concatenate all years and set year as second index
    df = pd.concat(dfs, ignore_index=False)
    if "Latitude" in df.columns:
        df = df.rename(columns={"Latitude": "Count"})
    df = df.set_index(grouping_col).set_index("year", append=True)
    return df.sort_index()


def _load_viirs_time_series_countries_2012_2017(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx",
    sheet_name="iso_upstream",
    multiplier=0.01,
):
    """ """
    df = pd.read_excel(pth, sheet_name=sheet_name).dropna(subset=["Country"])

    df = _clean_viirs_columns(df)

    df_bcm = df.melt(
        id_vars=["Country", "Flare_count"],
        value_vars=[col for col in df.columns if col.startswith("sum_BCM_")],
        var_name="year",
        value_name="BCM",
    )
    df_bcm["year"] = df_bcm["year"].str.replace("sum_BCM_", "")

    return df_bcm


def _load_viirs_countries_2017_plus(path, sheet_name, multiplier):
    """Load and clean VIIRS data from 2017 onwards"""
    df = pd.read_excel(path, sheet_name=sheet_name).dropna(subset=["Country"])
    df = _clean_viirs_columns(df)

    # Extract year from columns and save to new field
    df["year"] = (
        df.columns[df.columns.str.contains("BCM")][0].split("_")[1]
        if any(df.columns.str.contains("BCM"))
        else None
    )
    df.columns = df.columns.str.replace(r"_\d{4}$", "", regex=True)
    return df


def load_viirs_country_time_series_default(
    countries=["Iran", "Iraq", "Kuwait", "Oman", "Saudi Arabia", "United Arab Emirates"],
    observations_only=True,
):
    """
    Loads VIIRS flares datasets from 2012-2024, pulls default country aggregation (including
    offshore) and aligns by year

    TODO: load upstream and downstream separately
    """
    files = {
        # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx": {
        #     "sheet": None,
        #     "multiplier": None,
        # },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2017_web_v1.xlsx": {
            "sheet": None,
            "multiplier": None,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2018_web.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2019_web_v20201114.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2020_web_v1.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2021_web.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 0.01,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2022_v20230526_web.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 1,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2023_v20230614_web_IDmatch.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 1,
        },
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.xlsx": {
            "sheet": "countries upstream",
            "multiplier": 1,
        },
    }

    # All years in loop, 2012-2016 and 2017 special treatment
    dfs = []
    for pth, sheet_info in files.items():
        if np.isin(
            pth,
            [
                # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx",
                "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2017_web_v1.xlsx",
            ],
        ):
            df = _load_viirs_time_series_countries_2012_2017(pth)
        else:
            df = _load_viirs_countries_2017_plus(pth, sheet_info["sheet"], sheet_info["multiplier"])

        dfs.append(df)

    # Concatenate all years and set year as second index
    df = pd.concat(dfs, ignore_index=False)
    df = df.set_index("Country").set_index("year", append=True)
    return df.sort_index()


def _parse_msat_filename_date(filename):
    """Parse datetime from MSAT filename string

    Extracts the date-time stamp from filenames like:
    MSAT_L4_GrowingBox_c0DA60370_p3827_v00011000_20250614T111226Z_111258Z_pruned

    Returns datetime object from the timestamp (20250614T111226Z)
    """

    # Match pattern: YYYYMMDDTHHMMSSZ
    match = re.search(r"(\d{8}T\d{6}Z)", filename)
    if match:
        timestamp_str = match.group(1)
        return datetime.strptime(timestamp_str, "%Y%m%dT%H%M%SZ")
    return None


def load_edited_plume_origins(
    pth="/Volumes/metis/MSAT/l4_di/data/pruned_merged/origins_t92t55_edited.gpkg",
    fields=["flux", "flux_lo", "flux_hi", "IDMYC_manual", "IDMYC2_manual"],
):
    gdf = gpd.read_file(pth, index_col="id_key")  # [fields]
    gdf["datetime"] = gdf.file.apply(_parse_msat_filename_date)
    gdf["satellite"] = "MSAT"
    return gdf


def load_comb_msat_imeo_origins():
    gdf_msat = load_edited_plume_origins()
    gdf_imeo = load_viirs_24_matching().rename(columns={"IDMYC": "IDMYC_manual"})
    return gpd.GeoDataFrame(pd.concat([gdf_msat, gdf_imeo], ignore_index=True), crs=gdf_msat.crs)


# load_comb_msat_imeo_origins()


def load_iea_emissions(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/IEA/IEA_global_methane_tracker/edk_out/IEA Methane Emissions 2024.xlsx",
):
    df = pd.read_excel(pth)
    onshore_og_vf = (
        df[
            df["segment"].isin(["Gas pipelines and LNG facilities", "Onshore gas", "Onshore oil"])
            & df["reason"].isin(["Vented", "Flared"])
        ]
        .groupby("country")["emissions (kt)"]
        .sum()
    )
    onshore_og_vf.name = "IEA_onsh_vent_flare"

    onshore_og_f = (
        df[
            df["segment"].isin(["Gas pipelines and LNG facilities", "Onshore gas", "Onshore oil"])
            & df["reason"].isin(["Flared"])
        ]
        .groupby("country")["emissions (kt)"]
        .sum()
    )
    onshore_og_f.name = "IEA_onsh_flare"

    og_f = (
        df[
            df["segment"].isin(
                [
                    "Gas pipelines and LNG facilities",
                    "Onshore gas",
                    "Onshore oil",
                    "Offshore gas",
                    "Offshore oil",
                ]
            )
            & df["reason"].isin(["Flared"])
        ]
        .groupby("country")["emissions (kt)"]
        .sum()
    )
    og_f.name = "IEA_flare"
    return pd.DataFrame(
        {
            "IEA_onsh_vent_flare": onshore_og_vf / 1e3,
            "IEA_onsh_flare": onshore_og_f / 1e3,
            "IEA_flare": og_f / 1e3,
        }
    )  # in Mt / yr


def load_energy_institute(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/Energy-institute/Panel_format.xlsx",
    year=None,
):
    df = pd.read_excel(pth, usecols=["Country", "Year", "gasprod_bcm", "gasprod_ej", "oilprod_kbd"])
    if year is not None:
        df.query(f"Year == {year}", inplace=True)
    df["oilprod_ej_est"] = kbd2ej(df.oilprod_kbd)
    df["g_og_ratio"] = df.gasprod_ej / (df.gasprod_ej + df.oilprod_ej_est)
    return df


def load_energy_intensity(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/WoodMac/20251210_Production_Statistics.csv",
    nat_gas_ch4_fraction=0.8,
):
    """Input fields:
    Region	Gas versus oil production percentage	Oil and gas emissions (t/h)	Loss rates (%)	Energy intensity (kg CH4 / GJ)

    """
    df = pd.read_csv(pth, encoding="latin1")
    df["gas_production_t_hr"] = (
        df["Oil and gas emissions (t/h)"]
        / df["Loss rates (%)"]
        / nat_gas_ch4_fraction  # df["Gas versus oil production percentage"]
    )
    df[["Gas versus oil production percentage", "Loss rates (%)"]] *= 100
    df.rename(
        {
            "Kuwait†": "Kuwait",
            # "Gas versus oil production percentage": "Gas versus oil production",
            # "Loss rates (%)": "Loss rate",
        },
        inplace=True,
    )
    return df


def load_energy_intensity_v3(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/WoodMac/edk_out/20260109_Production_Statistics.xlsx",
    nat_gas_ch4_fraction=0.8,
):
    """Updated for v3 dataset from 1/9/2026, including production statistics
    Sheet 1 fields:
    Region	Gas versus oil production percentage	Gas production (kboe/d)	Oil and gas production (kboe/d)	Oil and gas emissions (t/h)	Loss rates (%)	Energy intensity (kg CH4 / GJ)
    """
    df = pd.read_excel(pth, sheet_name="Sheet1")
    df = df[~df["Region"].isin(["Zagros ", "Widyan"])]

    # for compatibility with my previous function
    df["gas_production_t_hr"] = (
        bcm2mt(kboe2mcm(df["Gas production (kboe/d)"]) / 1e6, ch4_frac=0.8) * 1e6 / 24
    )

    # Double-check
    # df["Energy intensity (kg CH4 / GJ) backup"] = (
    #     df["Oil and gas emissions (t/h)"]
    #     * 1000
    #     / (kboe2gj(df["Oil and gas production (kboe/d)"]) / 24)
    # )
    df[["Gas versus oil production percentage", "Loss rates (%)"]] *= 100
    df.rename(
        {
            "Kuwait ": "Kuwait",
            "United Arab Emirates": "United Arab Emirates",
            "Oil and gas production (kboe/d)": "Oil and gas production (kboed)",
        },
        inplace=True,
    )
    return df


def load_aggregation_uncertainties(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/James_EDF/v3/Uncertainties/ZAGROS_SAUDI_UAE_uncertainty_cleaned.xlsx",
    type="aggregation",
):
    """Load uncertainty as a fraction of scene means

    If type == "aggregation", uncertainty is for total flux. If type == "disaggregation", uncertainty
    is for ONG sector only
    """

    df = pd.read_excel(pth, sheet_name="Uncertainties_clean").rename(columns={"ID": "NAME"})
    if type == "aggregation":
        return (
            df[
                [
                    "NAME",
                    "Upper bound uncertainty from aggregation (fraction)",
                    "Lower bound uncertainty from aggregation (fraction)",
                ]
            ]
            .groupby("NAME")
            .mean()
        )
    elif type == "disaggregation":
        return df.query("Source == 'ONG_Area'")[
            [
                "NAME",
                "Upper bound uncertainty from aggregation + dissaggregation (fraction)",
                "Lower bound uncertainty from aggregation + dissaggregation (fraction)",
            ]
        ]
    else:
        raise ValueError


load_aggregation_uncertainties()


def load_wti(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/EIA/Cushing_OK_WTI_Spot_Price_FOB_annual.csv",
):
    df = pd.read_csv(pth, skiprows=4)
    df.rename(
        columns={"Cushing OK WTI Spot Price FOB Dollars per Barrel": "WTI_USD_per_bbl"},
        inplace=True,
    )
    return df.sort_values("Year")


def load_henry_hub(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/EIA/Henry_Hub_Natural_Gas_Spot_Price_annual.csv",
):
    df = pd.read_csv(pth, skiprows=4)
    df.rename(
        columns={
            "Henry Hub Natural Gas Spot Price Dollars per Million Btu": "Henry_Hub_USD_per_MMBtu"
        },
        inplace=True,
    )
    return df.sort_values("Year")
