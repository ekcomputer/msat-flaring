import pandas as pd
import geopandas as gpd
from units import kg_hr2mt_yr, bcm2mt, kbd2ej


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


def load_outline(pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_outline.gpkg"):
    """ represents the outline of observations, prior to intersecting with countries
    TODO: update with James 3 regions
    """
    gdf = gpd.read_file(pth)
    return gdf


def load_viirs(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    observed_region=False,
):
    if observed_region == True:
        mask = load_outline()
    df = gpd.read_file(pth, mask=mask)
    return df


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
