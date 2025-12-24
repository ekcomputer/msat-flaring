import geopandas as gpd
import pandas as pd

from units import bcm2mt, kbd2ej, kg_hr2mt_yr


def load_flares_by_country(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country_3regions.csv",
):
    """TODO: update with updated 3region outline (v. similar)"""
    return (
        pd.read_csv(pth, index_col="NAME")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )


def load_flares_by_complete_country(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country.csv",
):
    """Loads dataset of VIIRS flares summed by country, globally"""
    return (
        pd.read_csv(pth, index_col="NAME")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )


def load_outline(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_outline.gpkg",
):
    """represents the outline of observations, prior to intersecting with countries
    TODO: update with James 3 regions
    """
    gdf = gpd.read_file(pth)
    return gdf


def load_viirs_24(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    observed_region=False,
):
    """Loads VIIRS flares dataset for 2024, with optional boundary masking to observed region"""
    if observed_region == True:
        mask = load_outline()
    df = gpd.read_file(pth, mask=mask)
    return df


def _clean_viirs_columns(df):
    """Rename VIIRS dataframe columns to consistent naming convention"""
    rename_map = {
        "Avg_Temp_K": "Avg_temp.,_K_mean",
        "Clear_obs_2012": "Clear_obs_2012",
        "Clear_obs_2013": "Clear_obs_2013",
        "Clear_obs_2014": "Clear_obs_2014",
        "Detection freq. 2023": "Detection frequency 2023",
        "Detection freq. 2024": "Detection frequency 2024",
        "BCM_2017": "BCM 2017",
        "Avg. temp": "Avg. temp., K",
        "Avg temp., K": "Avg. temp., K",
        "Avg_Temp_K": "Avg. temp., K",
        "BCM 2017": "BCM_2017",
        # "'Detection freq.": "",
    }
    df = df.rename(columns=rename_map)
    df.columns = (
        df.columns.str.replace(".", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "_")
    )
    # Todo: drop all Detection frequency.. in favor of Detection_frequency_XXXX
    return df.rename(columns=rename_map)


def load_viirs_time_series():
    """Loads and concatenates VIIRS flares datasets from 2012-2024

    TODO: load upstream and downstream separately"""
    files = {
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.0298_2012-2016_web.xlsx": "flares_upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2017_web_v1.xlsx": "flares_upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2018_web.xlsx": "flares upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2019_web_v20201114.xlsx": "flare upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2020_web_v1.xlsx": "flare upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2021_web.xlsx": "flare upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2022_v20230526_web.xlsx": "flare upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2023_v20230614_web_IDmatch.xlsx": "flare upstream",
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.xlsx": "flare upstream",
    }
    dfs = [pd.read_excel(pth, sheet_name=sheet) for pth, sheet in files.items()]
    df = dfs[0]
    for d in dfs[1:]:
        print("1")
        df = df.merge(
            d,
            on=["Latitude", "Longitude"],
            how="outer",
            validate="one_to_one",
            suffixes=("", "_dup"),
        )
        df = df.drop(columns=[col for col in df.columns if col.endswith("_dup")])
    df = _clean_viirs_columns(df)

    # Rename BCM_XXXX columns to BCM and create a year field
    bcm_cols = [col for col in df.columns if col.startswith("BCM_")]
    df_melted = df.melt(
        id_vars="IDMYC",
        value_vars=bcm_cols,
        var_name="year",
        value_name="BCM",
    )

    temp_cols = [col for col in df.columns if col.startswith("Avg_temp_K")]
    df_melted = df_melted.merge(
        df.melt(
            id_vars="IDMYC",
            value_vars=temp_cols,
            var_name="year_temp",
            value_name="Temp_K",
        ),
        on="IDMYC",
    )

    detection_cols = [col for col in df.columns if col.startswith("Detection_frequency_")]
    df_melted = df_melted.merge(
        df.melt(
            id_vars="IDMYC",
            value_vars=detection_cols,
            var_name="year_detection",
            value_name="Detection_frequency",
        ),
        on="IDMYC",
    )

    clear_cols = [col for col in df.columns if col.startswith("Clear_obs_")]
    df_melted = df_melted.merge(
        df.melt(
            id_vars="IDMYC",
            value_vars=clear_cols,
            var_name="year_clear",
            value_name="Clear_obs",
        ),
        on="IDMYC",
    )
    df_melted["year"] = df_melted["year"].str.replace("BCM_", "").astype(int)
    df = df_melted
    return df


load_viirs_time_series()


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
):
    df = pd.read_excel(
        pth, usecols=["Country", "Year", "gasprod_bcm", "gasprod_ej", "oilprod_kbd"]
    ).query("Year == 2024")
    df["oilprod_ej_est"] = kbd2ej(df.oilprod_kbd)
    df["g_og_ratio"] = df.gasprod_ej / (df.gasprod_ej + df.oilprod_ej_est)
    return df


def load_energy_intensity(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Datasets/WoodMac/20251210_Production_Statistics.csv",
    nat_gas_ch4_fraction=0.8,
):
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
